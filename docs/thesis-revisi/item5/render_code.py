"""Render a light-theme code or terminal figure to PNG for the thesis.

Usage (one or more stacked sections, each with its own file-path bar):
  python3 render_code.py --out figure.png --lang python \
      --input a.txt --title app/services/a.py --start 36 \
      [--input b.txt --title app/services/b.py --start 55]

Input conventions, for excerpts that keep the source's own line numbers:
  * A line whose first non-blank characters are "#+" is an added explanatory comment.
    It is shown as a highlighted comment without a line number, so the numbers still match the source.
  * A line "@@ N" marks a gap: it is shown as an elision row and the next line is numbered N.
Languages: any Pygments lexer name (python, javascript, ...), or "console" for terminal output
(no line numbers; PASSED green, FAILED/ERROR red, SKIPPED yellow; the first line is the command).

Needs Pygments for Python and the globally installed Node Playwright (chromium, deviceScaleFactor 2).
"""
import argparse
import html
import json
import re
import subprocess
import tempfile
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name

# GitHub-light-like token colours.
TOKEN_CSS = """
.c, .c1, .cm, .ch, .cs { color:#6e7781; font-style:italic }
.k, .kn, .kd, .kr, .kc, .ow { color:#cf222e }
.kt, .nb, .bp { color:#0550ae }
.s, .s1, .s2, .sd, .sa, .se, .si, .dl { color:#0a3069 }
.sd { color:#6e7781 }
.m, .mi, .mf, .mh { color:#0550ae }
.nf, .fm { color:#8250df }
.nc { color:#953800 }
.nd { color:#8250df }
.o { color:#24292f }
"""

PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body {{ margin:0; padding:24px; background:#ffffff; display:inline-block;
       font-family:"DejaVu Sans Mono","Liberation Mono",Menlo,Consolas,monospace; }}
.figure {{ border:1px solid #d0d7de; border-radius:10px; overflow:hidden; background:#ffffff; margin-bottom:20px; }}
.bar {{ background:#f6f8fa; border-bottom:1px solid #d0d7de; padding:9px 16px; font-size:13px; color:#57606a;
        display:flex; align-items:center; gap:10px; }}
.dots span {{ display:inline-block; width:11px; height:11px; border-radius:50%; margin-right:5px; background:#d0d7de; }}
.bar b {{ color:#24292f; font-weight:600; }}
table {{ width:100%; border-collapse:collapse; font-size:{size}px; line-height:1.55; margin:10px 0; }}
td {{ padding:0 24px 0 0; white-space:pre; vertical-align:top; color:#24292f; }}
td.n {{ color:#8c959f; text-align:right; padding:0 14px 0 16px; user-select:none; width:2.2em; }}
tr.note td.code {{ background:#fff8c5; }}
tr.note td.n {{ background:#fff8c5; }}
tr.note .c1 {{ color:#4d5b1f; font-style:italic; font-weight:600; }}
tr.gap td {{ color:#8c959f; background:#f6f8fa; }}
pre.term {{ margin:0; padding:14px 18px; font-size:{size}px; line-height:1.5; color:#24292f; white-space:pre; }}
.cmd {{ color:#0550ae; font-weight:700; }}
.pass {{ color:#1a7f37; font-weight:700; }}
.fail {{ color:#cf222e; font-weight:700; }}
.skip {{ color:#9a6700; font-weight:700; }}
.rule {{ color:#6e7781; }}
{tokens}
</style></head><body>{sections}</body></html>"""


def bar(title):
    return f'<div class="bar"><span class="dots"><span></span><span></span><span></span></span><b>{html.escape(title)}</b></div>'


def highlighted(line, lexer):
    out = highlight(line, lexer, HtmlFormatter(nowrap=True))
    return out.rstrip("\n")


def code_section(text, title, start, lexer):
    rows, number = [], start
    for line in text.rstrip("\n").split("\n"):
        gap = re.fullmatch(r"\s*@@\s*(\d+)\s*", line)
        if gap:
            number = int(gap.group(1))
            rows.append('<tr class="gap"><td class="n">⋮</td><td class="code"> </td></tr>')
        elif line.lstrip().startswith("#+"):
            note = line.replace("#+", "#", 1)
            rows.append(f'<tr class="note"><td class="n"></td><td class="code">{highlighted(note, lexer)}</td></tr>')
        else:
            rows.append(f'<tr><td class="n">{number}</td><td class="code">{highlighted(line, lexer) or " "}</td></tr>')
            number += 1
    return f'<div class="figure">{bar(title)}<table>{"".join(rows)}</table></div>'


def console_section(text, title):
    lines = text.rstrip("\n").split("\n")
    out = []
    for index, line in enumerate(lines):
        escaped = html.escape(line)
        if index == 0:
            out.append(f'<span class="cmd">{escaped}</span>')
            continue
        escaped = re.sub(r"\bPASSED\b|\b\d+ passed\b", lambda m: f'<span class="pass">{m.group(0)}</span>', escaped)
        escaped = re.sub(r"\bFAILED\b|\bERROR\b|\b\d+ failed\b", lambda m: f'<span class="fail">{m.group(0)}</span>', escaped)
        escaped = re.sub(r"\bSKIPPED\b|\b\d+ skipped\b", lambda m: f'<span class="skip">{m.group(0)}</span>', escaped)
        if re.match(r"^=+ .* =+$|^=+$", line):
            escaped = f'<span class="rule">{escaped}</span>'
        out.append(escaped)
    return f'<div class="figure">{bar(title)}<pre class="term">{chr(10).join(out)}</pre></div>'


SCREENSHOT_JS = """
const { chromium } = require('playwright');
(async () => {
  const [page_path, out] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 800, height: 600 } });
  await page.goto('file://' + page_path);
  await page.locator('body').screenshot({ path: out });
  await browser.close();
})();
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", action="append", required=True, help="text file with the code or terminal output")
    parser.add_argument("--title", action="append", required=True, help="file-path bar text, one per --input")
    parser.add_argument("--start", action="append", type=int, help="first line number, one per --input (default 1)")
    parser.add_argument("--lang", default="python")
    parser.add_argument("--size", type=int, default=15, help="font size in px")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if len(args.title) != len(args.input):
        parser.error("give one --title per --input")
    starts = args.start or [1] * len(args.input)
    if len(starts) != len(args.input):
        parser.error("give one --start per --input, or none")
    sections = []
    for path, title, start in zip(args.input, args.title, starts):
        text = Path(path).read_text(encoding="utf-8")
        if args.lang == "console":
            sections.append(console_section(text, title))
        else:
            sections.append(code_section(text, title, start, get_lexer_by_name(args.lang)))
    page = PAGE.format(size=args.size, tokens=TOKEN_CSS, sections="".join(sections))
    with tempfile.TemporaryDirectory() as tmp:
        page_path, script = Path(tmp, "figure.html"), Path(tmp, "shot.js")
        page_path.write_text(page, encoding="utf-8")
        script.write_text(SCREENSHOT_JS, encoding="utf-8")
        subprocess.run(["node", str(script), str(page_path), str(Path(args.out).resolve())], check=True)
    print(json.dumps({"out": args.out}))


if __name__ == "__main__":
    main()
