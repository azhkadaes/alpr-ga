import argparse
import csv
from datetime import datetime
from math import ceil, isfinite

def distance(a, b):
    previous = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(x != y)))
        previous = current
    return previous[-1]

def rows(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))

def normalized(value):
    return "".join(value.upper().split())

def ocr(data, threshold=0):
    selected = [r for r in data if float(r["confidence"]) >= threshold]
    errors = sum(distance(normalized(r["ground_truth"]), normalized(r["prediction"])) for r in selected)
    chars = sum(len(normalized(r["ground_truth"])) for r in selected)
    exact = sum(normalized(r["ground_truth"]) == normalized(r["prediction"]) for r in selected)
    return {"threshold": threshold, "cer": errors/chars if chars else 1.0,
            "exact_plate_accuracy": exact/len(selected) if selected else 0,
            "coverage": len(selected)/len(data) if data else 0}


def system_metrics(data):
    """Every labeled crossing stays in the accuracy and coverage denominators."""
    total = len(data)
    if any(row["expected_decision"] not in {"Diterima", "Ditolak"} for row in data):
        raise ValueError("Ground truth must be Diterima or Ditolak")
    decisions = [row for row in data if row["actual_decision"] in {"Diterima", "Ditolak"}]
    correct = sum(r["expected_decision"] == r["actual_decision"] for r in data)
    negatives = sum(r["expected_decision"] == "Ditolak" for r in data)
    false_authorizations = sum(r["expected_decision"] == "Ditolak" and r["actual_decision"] == "Diterima" for r in data)
    latencies = []
    for row in data:
        if not row.get("displayed_at"):
            continue
        captured = datetime.fromisoformat(row["captured_at"].replace("Z", "+00:00"))
        displayed = datetime.fromisoformat(row["displayed_at"].replace("Z", "+00:00"))
        if captured.tzinfo is None or displayed.tzinfo is None:
            raise ValueError("Latency timestamps must include timezones")
        value = (displayed - captured).total_seconds() * 1000
        if value < 0 or not isfinite(value):
            raise ValueError("Latency must be finite and nonnegative")
        latencies.append(value)
    latencies.sort()
    def percentile(fraction):
        return latencies[max(0, ceil(len(latencies) * fraction) - 1)] if latencies else None
    return {"total_crossings": total, "decision_coverage": len(decisions)/total if total else 0,
            "decision_accuracy": correct/total if total else 0,
            "false_authorizations": false_authorizations,
            "false_authorization_rate": false_authorizations/negatives if negatives else None,
            "latency_samples": len(latencies), "latency_coverage": len(latencies)/total if total else 0,
            "mean_latency_ms": sum(latencies)/len(latencies) if latencies else None,
            "p50_latency_ms": percentile(.5), "p95_latency_ms": percentile(.95),
            "max_latency_ms": max(latencies) if latencies else None,
            "under_2000_ms": sum(v <= 2000 for v in latencies)/total if total else 0}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["ocr", "threshold", "system"])
    parser.add_argument("csv")
    args = parser.parse_args()
    data = rows(args.csv)
    if args.mode == "ocr":
        print(ocr(data))
    elif args.mode == "threshold":
        for threshold in [x/100 for x in range(50, 100, 5)]:
            print(ocr(data, threshold))
    else:
        print(system_metrics(data))

if __name__ == "__main__":
    main()
