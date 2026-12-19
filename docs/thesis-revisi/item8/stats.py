"""Descriptive statistics for the scored bench runs and the UAT (thesis item 8).

Run from the repository root:

    python docs/thesis-revisi/item8/stats.py

Writes stats.json beside this file, then draws the two figures
(latency-distribution and uat-outcomes, PNG and SVG) from those numbers.
Every input below is copied from Chapter 4 of the thesis and from the
2026-11-19 bench record in docs/WINDOWS_RUNBOOK.md (section 8).
"""

import json
import statistics
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
LATENCY_LIMIT_MS = 2000

# Passages 1-3 are scored in crossing order against data/standin/ground-truth.csv.
# The runbook lists run 2 as 523, 660 and 626 ms in that order, so passage 2
# is 660 ms, not the 626 ms that a sorted listing would suggest.
RUNS = {
    "Run 1": {
        "setup": "MySQL in a container, API and dashboard native (option B)",
        "passages": [
            {"plate": "B 1020 ZFN", "expected": "Diterima", "observed": "Diterima", "latency_ms": 334},
            {"plate": "B 2082 TKE", "expected": "Ditolak", "observed": "Ditolak", "latency_ms": 856},
            {"plate": "B 1134 RFW", "expected": "Ditolak", "observed": "Ditolak", "latency_ms": 591},
        ],
        "reference_characters": 24,
        "character_errors": 0,
    },
    "Run 2": {
        "setup": "All services in Docker Compose (option A)",
        "passages": [
            {"plate": "B 1020 ZFN", "expected": "Diterima", "observed": "Diterima", "latency_ms": 523},
            {"plate": "B 2082 TKE", "expected": "Ditolak", "observed": "Ditolak", "latency_ms": 660},
            {"plate": "B 1134 RFW", "expected": "Ditolak", "observed": "Ditolak", "latency_ms": 626},
        ],
        "reference_characters": 24,
        "character_errors": 0,
    },
}

UAT_DATE = "2026-11-23"
UAT_SCENARIOS = [
    {"id": "UAT-01", "plate": "B 1020 ZFN", "whitelist": "active", "decision": "Diterima",
     "gate": "opened", "latency_ms": 334, "result": "Pass"},
    {"id": "UAT-02", "plate": "B 2082 TKE", "whitelist": "not registered", "decision": "Ditolak",
     "gate": "stayed closed", "latency_ms": 856, "result": "Pass"},
    {"id": "UAT-03", "plate": "B 1134 RFW", "whitelist": "inactive", "decision": "Ditolak",
     "gate": "stayed closed", "latency_ms": 591, "result": "Pass"},
]
UAT_SIGN_OFF = [
    {"role": "Acceptance owner", "decision": "Accept"},
    {"role": "Security Officer", "decision": "Accept"},
    {"role": "Admin", "decision": "Accept"},
]
UAT_DEFECTS = 0


def to_ms(value):
    """Round half up: Python's round() would turn the pooled median 608.5 into 608."""
    return int(Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def describe(latencies):
    """Latency descriptives; SD is the sample SD (n - 1), as the runs are samples."""
    n = len(latencies)
    mean = statistics.mean(latencies)
    lowest, highest = min(latencies), max(latencies)
    return {
        "n": n,
        "mean_ms": to_ms(mean),
        "mean_ms_exact": round(mean, 2),
        "median_ms": to_ms(statistics.median(latencies)),
        "median_ms_exact": statistics.median(latencies),
        "sd_ms": round(statistics.stdev(latencies), 1),
        "min_ms": lowest,
        "max_ms": highest,
        "range_ms": highest - lowest,
        "max_pct_of_limit": round(100 * highest / LATENCY_LIMIT_MS, 1),
        "headroom_ms": LATENCY_LIMIT_MS - highest,
        "within_limit": f"{sum(x <= LATENCY_LIMIT_MS for x in latencies)} of {n}",
    }


def confusion(passages):
    """Positive = Diterima: a false accept lets an unauthorised vehicle in."""
    tp = sum(p["expected"] == p["observed"] == "Diterima" for p in passages)
    tn = sum(p["expected"] == p["observed"] == "Ditolak" for p in passages)
    fp = sum(p["expected"] == "Ditolak" and p["observed"] == "Diterima" for p in passages)
    fn = sum(p["expected"] == "Diterima" and p["observed"] == "Ditolak" for p in passages)
    n = len(passages)

    def rate(count, total):
        return {"count": count, "of": total, "text": f"{count} of {total}",
                "pct": round(100 * count / total, 1)}

    return {
        "TP": tp, "TN": tn, "FP": fp, "FN": fn, "n": n,
        "accuracy": rate(tp + tn, n),
        "false_accept_rate": rate(fp, fp + tn),
        "false_reject_rate": rate(fn, fn + tp),
    }


def compute():
    per_run = {name: describe([p["latency_ms"] for p in run["passages"]]) for name, run in RUNS.items()}
    all_passages = [p for run in RUNS.values() for p in run["passages"]]
    per_run["Pooled"] = describe([p["latency_ms"] for p in all_passages])

    chars = sum(run["reference_characters"] for run in RUNS.values())
    errors = sum(run["character_errors"] for run in RUNS.values())
    passed = sum(s["result"] == "Pass" for s in UAT_SCENARIOS)
    accepted = sum(s["decision"] == "Accept" for s in UAT_SIGN_OFF)
    return {
        "latency_limit_ms": LATENCY_LIMIT_MS,
        "inputs": {"runs": RUNS, "uat_scenarios": UAT_SCENARIOS, "uat_sign_off": UAT_SIGN_OFF},
        "table_a_latency": per_run,
        "run2_minus_run1": {
            "mean_ms": per_run["Run 2"]["mean_ms"] - per_run["Run 1"]["mean_ms"],
            "median_ms": per_run["Run 2"]["median_ms"] - per_run["Run 1"]["median_ms"],
            "sd_ms": round(per_run["Run 2"]["sd_ms"] - per_run["Run 1"]["sd_ms"], 1),
            "range_ms": per_run["Run 2"]["range_ms"] - per_run["Run 1"]["range_ms"],
        },
        "table_b_decisions_pooled": confusion(all_passages),
        "cer_pooled": {"errors": errors, "reference_characters": chars,
                       "text": f"{errors} of {chars}", "pct": round(100 * errors / chars, 1)},
        "table_c_uat": {
            "date": UAT_DATE,
            "scenarios_passed": f"{passed} of {len(UAT_SCENARIOS)}",
            "pass_rate_pct": round(100 * passed / len(UAT_SCENARIOS), 1),
            "sign_off_accepted": f"{accepted} of {len(UAT_SIGN_OFF)}",
            "sign_off": UAT_SIGN_OFF,
            "defects": UAT_DEFECTS,
        },
    }


# --- Figures ---------------------------------------------------------------
# Light mode only. Colours are the dataviz reference palette: slots 1 and 3
# (blue, aqua) match docs/figures/thesis/passage-latency.png so the two runs
# keep the same colour across the thesis; aqua is under 3:1 on white, so every
# point carries a visible label. Pass/Accept use the status "good" green, always
# with a text label, never colour alone.
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
RUN_COLOURS = {"Run 1": "#257de0", "Run 2": "#00b894", "Pooled": "#666666"}
GOOD, CRITICAL = "#0aac23", "#dc3c3d"
WIDTH_IN = 16 / 2.54  # 16 cm, the A4 text width
DPI = 300  # 2x a 150 dpi print baseline

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Liberation Serif", "Times New Roman", "DejaVu Serif"],
    "font.size": 10,
    "axes.edgecolor": "#999999",
    "axes.labelcolor": INK,
    "xtick.color": INK_2,
    "ytick.color": INK_2,
    "text.color": INK,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "svg.fonttype": "none",
})


def save(fig, name):
    for ext in ("png", "svg"):
        fig.savefig(HERE / f"{name}.{ext}", dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def latency_figure(stats):
    groups = {name: [p["latency_ms"] for p in run["passages"]] for name, run in RUNS.items()}
    groups["Pooled"] = groups["Run 1"] + groups["Run 2"]
    names = {"Run 1": "Run 1 (native)", "Run 2": "Run 2 (Docker Compose)", "Pooled": "Pooled (n = 6)"}

    fig, ax = plt.subplots(figsize=(WIDTH_IN, 4.0))
    ticks = []
    for x, (name, values) in enumerate(groups.items()):
        desc = stats["table_a_latency"][name]
        # Mean and median values go under the axis: inline they collide with the points.
        ticks.append(f"{names[name]}\nmean {desc['mean_ms']} · median {desc['median_ms']}")
        ax.hlines(desc["mean_ms"], x - 0.2, x + 0.2, color=INK, lw=2, zorder=2)
        ax.hlines(desc["median_ms"], x - 0.2, x + 0.2, color=INK, lw=1.2, ls=(0, (2, 2)), zorder=2)
        source = (["Run 1"] * 3 + ["Run 2"] * 3) if name == "Pooled" else [name] * 3
        for value, run in zip(values, source):
            # Pooled points split by run so the close 591/626/660 ms values do not hide each other.
            shift = 0 if name != "Pooled" else (-0.07 if run == "Run 1" else 0.07)
            ax.scatter(x + shift, value, s=46, color=RUN_COLOURS[run], edgecolor="white",
                       linewidth=1.5, zorder=3)
        if name == "Pooled":
            continue
        # Labels sit left of the strip, pushed apart where two passages are close (626/660 ms).
        placed = []
        for i, value in sorted(enumerate(values), key=lambda item: item[1]):
            y = value if not placed or value - placed[-1] >= 80 else placed[-1] + 80
            placed.append(y)
            ax.text(x - 0.26, y, f"Passage {i + 1}: {value}", ha="right", va="center", fontsize=8)

    ax.axhline(LATENCY_LIMIT_MS, color=CRITICAL, lw=1.4, ls=(0, (5, 3)), zorder=1)
    ax.text(2.45, LATENCY_LIMIT_MS + 30, "Limit: 2,000 ms", ha="right", va="bottom", fontsize=9)

    ax.set_xticks(range(3), ticks)
    ax.set_xlim(-0.75, 2.5)
    ax.set_ylim(0, 2200)
    ax.set_yticks(range(0, 2001, 500))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("Passage latency (ms)")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="x", length=0)

    key = [
        plt.Line2D([], [], color=INK, lw=2, label="Mean"),
        plt.Line2D([], [], color=INK, lw=1.2, ls=(0, (2, 2)), label="Median"),
        plt.Line2D([], [], marker="o", ls="", color=RUN_COLOURS["Run 1"], label="Run 1 passage"),
        plt.Line2D([], [], marker="o", ls="", color=RUN_COLOURS["Run 2"], label="Run 2 passage"),
    ]
    ax.legend(handles=key, loc="upper center", bbox_to_anchor=(0.5, 1.14), ncol=4,
              frameon=False, fontsize=9, handlelength=1.8)
    save(fig, "latency-distribution")


def uat_figure(stats):
    rows = [
        ("Test scenarios", [s["id"] for s in UAT_SCENARIOS],
         [s["result"] == "Pass" for s in UAT_SCENARIOS], "Pass", "Fail"),
        ("Sign-off", [s["role"] for s in UAT_SIGN_OFF],
         [s["decision"] == "Accept" for s in UAT_SIGN_OFF], "Accept", "Not accepted"),
    ]
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 1.8))
    for y, (title, names, ok, yes, no) in enumerate(reversed(rows)):
        for i, (name, good) in enumerate(zip(names, ok)):
            # A 2 px white edge separates the segments of the stacked bar.
            ax.barh(y, 1, left=i, height=0.62, color=GOOD if good else CRITICAL,
                    edgecolor="white", linewidth=2)
            ax.text(i + 0.5, y, f"{name}\n{yes if good else no}", ha="center", va="center",
                    fontsize=8.5, color="white", fontweight="bold")
        passed = sum(ok)
        ax.text(len(names) + 0.08, y, f"{yes}: {passed} of {len(ok)}\n{no}: {len(ok) - passed}",
                va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r[0] for r in reversed(rows)])
    ax.set_xlim(0, 3.9)
    ax.set_xticks([])
    for side in ("top", "right", "bottom", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0, labelsize=10, labelcolor=INK)
    defects = stats["table_c_uat"]["defects"]
    ax.set_title(f"UAT on 23/11/2026: {stats['table_c_uat']['scenarios_passed']} scenarios passed, "
                 f"{defects} defects", fontsize=10, loc="left", color=INK)
    save(fig, "uat-outcomes")


if __name__ == "__main__":
    result = compute()
    (HERE / "stats.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    latency_figure(result)
    uat_figure(result)
    print(json.dumps({k: result[k] for k in ("table_a_latency", "run2_minus_run1",
                                             "table_b_decisions_pooled", "cer_pooled")}, indent=1))
