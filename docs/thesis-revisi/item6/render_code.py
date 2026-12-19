"""Render annotated code excerpts and terminal output as light-mode PNG figures.

    python docs/thesis-revisi/item6/render_code.py            # every figure in figures.py
    python docs/thesis-revisi/item6/render_code.py 4.10 4.24  # only these figures

An excerpt is built from the repository's current files, never retyped: each
block names a file and line ranges, and the explanatory comments are added on
their own (unnumbered) lines or at the end of a line. The true line numbers of
the file stay in the gutter; skipped lines show as a "..." marker.

For each panel the script writes src/<name>.txt (the exact text in the image,
with line numbers) and <name>.png (Pygments -> HTML -> Playwright screenshot at
deviceScaleFactor 2). Playwright is the Node package already installed on this
machine; nothing is installed.
"""

from __future__ import annotations

import html
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pygments.lexers import get_lexer_by_name
from pygments.token import Token

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SRC = HERE / "src"
WIDTH = 900  # CSS px; fits an A4 portrait text block at a legible scale

COMMENT_PREFIX = {"python": "#", "tsx": "//", "typescript": "//", "json": "//", "yaml": "#"}

# GitHub-light palette; comments are green italic so the added documentation stands out.
TOKEN_COLORS = [
    (Token.Comment, "color:#2f7a3d;font-style:italic"),
    (Token.Literal.String.Doc, "color:#2f7a3d;font-style:italic"),
    (Token.Keyword.Constant, "color:#0550ae"),
    (Token.Keyword, "color:#cf222e"),
    (Token.Operator.Word, "color:#cf222e"),
    (Token.Name.Builtin.Pseudo, "color:#0550ae"),
    (Token.Name.Builtin, "color:#953800"),
    (Token.Name.Function, "color:#8250df"),
    (Token.Name.Class, "color:#953800"),
    (Token.Name.Decorator, "color:#8250df"),
    (Token.Name.Tag, "color:#116329"),
    (Token.Name.Attribute, "color:#0550ae"),
    (Token.Name.Other, "color:#24292f"),
    (Token.Literal.String, "color:#0a3069"),
    (Token.Literal.Number, "color:#0550ae"),
    (Token.Name.Namespace, "color:#24292f"),
    (Token.Name.Property, "color:#0550ae"),
]


def style_for(token) -> str:
    for kind, css in TOKEN_COLORS:
        if token in kind:
            return css
    return ""


@dataclass
class Block:
    """Lines of one file. notes: comment lines inserted above a line; tail: comment appended to a line."""
    path: str
    ranges: list[tuple[int, int]]
    lang: str = "python"
    notes: dict[int, str | list[str]] = field(default_factory=dict)
    tail: dict[int, str] = field(default_factory=dict)


@dataclass
class Terminal:
    """Captured console output, shown verbatim under a "$ command" header."""
    command: str
    output: str
    cwd: str = ""


@dataclass
class Panel:
    name: str  # file stem, e.g. fig-4-10-a
    label: str  # shown at the right of the header, e.g. "(a) Model initialization"
    blocks: list[Block | Terminal]


def indent_of(text: str) -> str:
    return text[: len(text) - len(text.lstrip())]


def excerpt(block: Block) -> list[tuple[str, str]]:
    """(gutter, text) rows; gutter is the true line number, "" for an added comment, "⋮" for skipped lines."""
    lines = (REPO / block.path).read_text(encoding="utf-8").split("\n")
    prefix = COMMENT_PREFIX[block.lang]
    rows: list[tuple[str, str]] = []
    for index, (start, end) in enumerate(block.ranges):
        if index:
            # The marker takes the indentation of the first non-blank skipped line.
            gap = lines[block.ranges[index - 1][1]:start - 1]
            skipped = next((line for line in gap if line.strip()), "")
            rows.append(("⋮", f"{indent_of(skipped)}{prefix} ..."))
        for number in range(start, end + 1):
            text = lines[number - 1]
            notes = block.notes.get(number, [])
            for note in [notes] if isinstance(notes, str) else notes:
                rows.append(("", f"{indent_of(text)}{prefix} {note}"))
            if number in block.tail:
                text = f"{text}  {prefix} {block.tail[number]}"
            rows.append((str(number), text))
    unused = set(block.notes) | set(block.tail)
    unused -= {n for s, e in block.ranges for n in range(s, e + 1)}
    if unused:
        raise SystemExit(f"{block.path}: comments on lines outside the excerpt: {sorted(unused)}")
    return rows


def highlight(texts: list[str], lang: str) -> list[str]:
    """Highlight the excerpt as one text, so multi-line tokens keep their colour, then split into lines."""
    lexer = get_lexer_by_name(lang, stripnl=False, ensurenl=False)
    out, current = [], []
    for token, value in lexer.get_tokens("\n".join(texts)):
        css = style_for(token)
        for i, part in enumerate(value.split("\n")):
            if i:
                out.append("".join(current))
                current = []
            if part:
                escaped = html.escape(part)
                current.append(f'<span style="{css}">{escaped}</span>' if css else escaped)
    out.append("".join(current))
    return out[: len(texts)]


def strip_spaces(markup: str, count: int) -> str:
    """Drop the first `count` spaces of the visible text, wherever the highlighter put them in tags."""
    out, i = [], 0
    while i < len(markup) and count:
        if markup[i] == "<":
            end = markup.index(">", i) + 1
            out.append(markup[i:end])
            i = end
        elif markup[i] == " ":
            count -= 1
            i += 1
        else:
            break
    return "".join(out) + markup[i:]


def ranges_label(ranges: list[tuple[int, int]]) -> str:
    return "lines " + ", ".join(f"{s}–{e}" if s != e else str(s) for s, e in ranges)


TERMINAL_RULES = [
    (re.compile(r"\bPASSED\b"), "color:#1a7f37;font-weight:600"),
    (re.compile(r"\bFAILED\b|\bERROR\b"), "color:#cf222e;font-weight:600"),
    (re.compile(r"\bSKIPPED\b"), "color:#9a6700;font-weight:600"),
    (re.compile(r"\d+ passed"), "color:#1a7f37;font-weight:600"),
    (re.compile(r"\d+ skipped"), "color:#9a6700"),
    (re.compile(r"\d+ warnings?"), "color:#9a6700"),
]


def terminal_line(text: str) -> str:
    spans: list[tuple[int, int, str]] = []
    for pattern, css in TERMINAL_RULES:
        for m in pattern.finditer(text):
            if not any(s < m.end() and m.start() < e for s, e, _ in spans):
                spans.append((m.start(), m.end(), css))
    out, pos = [], 0
    for start, end, css in sorted(spans):
        out.append(html.escape(text[pos:start]))
        out.append(f'<span style="{css}">{html.escape(text[start:end])}</span>')
        pos = end
    out.append(html.escape(text[pos:]))
    return "".join(out)


CSS = f"""
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ background: #ffffff; padding: 12px; width: {WIDTH + 24}px; }}
.fig {{ width: {WIDTH}px; display: flex; flex-direction: column; gap: 12px; }}
.card {{ border: 1px solid #d0d7de; border-radius: 8px; overflow: hidden; background: #ffffff; }}
.head {{ background: #f6f8fa; border-bottom: 1px solid #d0d7de; padding: 7px 12px; display: flex;
        justify-content: space-between; gap: 12px; font: 500 13px/1.4 Inter, 'DejaVu Sans', sans-serif;
        color: #24292f; }}
.head .path {{ font-family: 'JetBrains Mono', 'DejaVu Sans Mono', monospace; font-size: 12.5px; }}
.head .range {{ color: #57606a; font-weight: 400; }}
.head .label {{ color: #57606a; font-weight: 400; white-space: nowrap; }}
table {{ border-collapse: collapse; width: 100%; font: 14px/1.5 'JetBrains Mono', 'DejaVu Sans Mono', monospace;
         color: #24292f; }}
td.n {{ width: 1%; min-width: 44px; padding: 0 10px 0 12px; text-align: right; color: #8c959f; background: #f6f8fa;
        border-right: 1px solid #eaeef2; user-select: none; vertical-align: top; white-space: nowrap; }}
td.c {{ padding: 0 12px; white-space: pre-wrap; overflow-wrap: anywhere; vertical-align: top; }}
tr:first-child td {{ padding-top: 6px; }} tr:last-child td {{ padding-bottom: 6px; }}
tr.added td.c {{ background: #f3faf4; }}
tr.gap td {{ color: #8c959f; }}
.term {{ font: 14px/1.5 'JetBrains Mono', 'DejaVu Sans Mono', monospace; color: #24292f; padding: 8px 12px;
         white-space: pre-wrap; overflow-wrap: anywhere; }}
/* After the font shorthands, which reset it: no "->" or "!=" ligatures in code. */
table, .term, .head .path {{ font-variant-ligatures: none; font-feature-settings: "liga" 0, "calt" 0; }}
.prompt {{ color: #0550ae; font-weight: 600; }}
"""


def block_html(block: Block | Terminal, label: str) -> str:
    label_html = f'<span class="label">{html.escape(label)}</span>' if label else ""
    if isinstance(block, Terminal):
        cwd = f'<span class="range">{html.escape(block.cwd)}</span> ' if block.cwd else ""
        head = f'<div class="head"><span class="path">{cwd}<span class="prompt">$</span> {html.escape(block.command)}</span>{label_html}</div>'
        body = "\n".join(terminal_line(line) for line in block.output.rstrip("\n").split("\n"))
        return f'<div class="card">{head}<div class="term">{body}</div></div>'
    rows = excerpt(block)
    lit = highlight([text for _, text in rows], block.lang)
    body = []
    for (gutter, text), code in zip(rows, lit):
        cls = "added" if gutter == "" else "gap" if gutter == "⋮" else ""
        # A wrapped line continues under its own indentation plus 4 columns, not at the left margin.
        depth = len(indent_of(text).expandtabs(4))
        hang = f' style="padding-left:calc(12px + {depth + 4}ch);text-indent:-4ch"'
        body.append(f'<tr class="{cls}"><td class="n">{gutter}</td>'
                    f'<td class="c"{hang}>{strip_spaces(code, depth) or " "}</td></tr>')
    head = (f'<div class="head"><span class="path">{html.escape(block.path)} '
            f'<span class="range">· {ranges_label(block.ranges)}</span></span>{label_html}</div>')
    return f'<div class="card">{head}<table>{"".join(body)}</table></div>'


def panel_text(panel: Panel) -> str:
    out = []
    for block in panel.blocks:
        if isinstance(block, Terminal):
            out += [f"$ {block.command}", block.output.rstrip("\n"), ""]
            continue
        out.append(f"== {block.path} ({ranges_label(block.ranges)})")
        out += [f"{gutter:>4} | {text}" for gutter, text in excerpt(block)]
        out.append("")
    return "\n".join(out)


def panel_html(panel: Panel) -> str:
    cards = [block_html(b, panel.label if i == 0 else "") for i, b in enumerate(panel.blocks)]
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head>"
            f"<body><div class='fig'>{''.join(cards)}</div></body></html>")


SHOOT = r"""
const { chromium } = require('playwright');
(async () => {
  const jobs = JSON.parse(process.argv[1]);
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 960, height: 600 } });
  for (const [htmlPath, pngPath] of jobs) {
    await page.goto('file://' + htmlPath);
    await page.evaluate(() => document.fonts.ready);
    await (await page.$('.fig')).screenshot({ path: pngPath, omitBackground: false });
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def render(panels: list[Panel]) -> list[Path]:
    SRC.mkdir(exist_ok=True)
    jobs, outputs = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for panel in panels:
            (SRC / f"{panel.name}.txt").write_text(panel_text(panel), encoding="utf-8")
            page = Path(tmp) / f"{panel.name}.html"
            page.write_text(panel_html(panel), encoding="utf-8")
            png = HERE / f"{panel.name}.png"
            jobs.append([str(page), str(png)])
            outputs.append(png)
        subprocess.run(["node", "-e", SHOOT, json.dumps(jobs)], check=True)
    return outputs


def load_figures() -> dict[str, list[Panel]]:
    spec = importlib.util.spec_from_file_location("figures", HERE / "figures.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["figures"] = module
    # figures.py imports Block/Panel/Terminal from this module; reuse it rather than importing it twice.
    sys.modules["render_code"] = sys.modules[__name__]
    spec.loader.exec_module(module)
    return module.FIGURES


def main() -> None:
    figures = load_figures()
    wanted = sys.argv[1:] or list(figures)
    panels = [p for key in wanted for p in figures[key]]
    for png in render(panels):
        print(png.relative_to(REPO))


if __name__ == "__main__":
    main()
