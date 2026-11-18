"""Research evaluation: OCR and threshold metrics from CSV files, and the system report for one run."""
import argparse
import csv
from datetime import datetime, timezone
from math import ceil
from statistics import mean, median
from sqlalchemy import select
from app.db.models import Passage
from app.db.session import SessionLocal
from app.services.inference.decision import plate_key

DECISIONS = ("Diterima", "Ditolak")
ACCURACY_TARGET = 0.90
CER_LIMIT = 0.10
LATENCY_LIMIT_MS = 2000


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

def ocr(data, threshold=0):
    selected = [r for r in data if float(r["confidence"]) >= threshold]
    errors = sum(distance(plate_key(r["ground_truth"]), plate_key(r["prediction"])) for r in selected)
    chars = sum(len(plate_key(r["ground_truth"])) for r in selected)
    exact = sum(plate_key(r["ground_truth"]) == plate_key(r["prediction"]) for r in selected)
    return {"threshold": threshold, "cer": errors/chars if chars else 1.0,
            "exact_plate_accuracy": exact/len(selected) if selected else 0,
            "coverage": len(selected)/len(data) if data else 0}


def crossing_order(ground_truth):
    """The ground-truth rows sorted by crossing order, after checking each row can be scored."""
    if not ground_truth:
        raise ValueError("Ground truth has no rows")
    for column in ("crossing_order", "expected_plate", "expected_decision"):
        if column not in ground_truth[0]:
            raise ValueError(f"Ground truth needs a {column} column")
    ordered = sorted(ground_truth, key=lambda row: int(row["crossing_order"]))
    orders = [int(row["crossing_order"]) for row in ordered]
    if len(set(orders)) != len(orders):
        raise ValueError("Each crossing_order must appear once")
    for row in ordered:
        if row["expected_decision"] not in DECISIONS:
            raise ValueError(f"Crossing {row['crossing_order']}: expected_decision must be Diterima or Ditolak")
        if not plate_key(row["expected_plate"] or ""):
            raise ValueError(f"Crossing {row['crossing_order']}: expected_plate is empty")
    return ordered


def passage_latency_ms(passage):
    """Line crossing to the dashboard showing the access decision (ADR 0001); None if never displayed."""
    if passage is None or passage.displayed_at is None:
        return None
    value = (passage.displayed_at - passage.crossed_at).total_seconds() * 1000
    # The worker, API and browser share one clock, so a negative value means bad data, not a fast system.
    if value < 0:
        raise ValueError(f"Passage {passage.id} was displayed before it crossed the approach line")
    return value


def system_report(ground_truth, passages):
    """Pair a run's passages with the ground truth in crossing order and score them against the thesis thresholds.

    Every ground-truth row stays in the denominators: a recognition failure, a
    missing passage or a passage never displayed counts against accuracy,
    coverage and the 2,000 ms share rather than being left out.
    """
    expected = crossing_order(ground_truth)
    run = sorted(passages, key=lambda passage: passage.crossed_at)
    total = len(expected)
    lines = []
    for i, row in enumerate(expected):
        passage = run[i] if i < len(run) else None
        lines.append({"crossing_order": int(row["crossing_order"]),
                      "expected_plate": row["expected_plate"], "expected_decision": row["expected_decision"],
                      "passage_id": passage.id if passage else None,
                      "plate": passage.plate if passage else None,
                      "decision": passage.decision if passage else None,
                      "failure_type": passage.failure_type if passage else None,
                      "status": passage.status if passage else None,
                      "latency_ms": passage_latency_ms(passage)})

    recap = {wanted: {got: 0 for got in (*DECISIONS, None)} for wanted in DECISIONS}
    for line in lines:
        recap[line["expected_decision"]][line["decision"] if line["decision"] in DECISIONS else None] += 1
    correct = recap["Diterima"]["Diterima"] + recap["Ditolak"]["Ditolak"]
    automatic = sum(recap[wanted][got] for wanted in DECISIONS for got in DECISIONS)
    accuracy = correct / total

    read = [line for line in lines if line["plate"]]
    character_errors = sum(distance(plate_key(l["expected_plate"]), plate_key(l["plate"])) for l in read)
    reference_characters = sum(len(plate_key(l["expected_plate"])) for l in read)
    exact = sum(plate_key(l["expected_plate"]) == plate_key(l["plate"]) for l in read)
    cer = character_errors / reference_characters if read else None

    latencies = sorted(l["latency_ms"] for l in lines if l["latency_ms"] is not None)
    within = sum(value <= LATENCY_LIMIT_MS for value in latencies)

    criteria = {"passage_count": len(run) == total,
                "decision_accuracy": accuracy >= ACCURACY_TARGET,
                "cer": cer is not None and cer <= CER_LIMIT,
                "latency": within == total}
    return {
        "ground_truth_rows": total, "passages": len(run),
        "extra_passages": run[total:],
        "lines": lines,
        "correct": correct, "decision_accuracy": accuracy,
        "automatic": automatic, "coverage": automatic / total,
        "recap": recap,
        "entitled": sum(recap["Diterima"].values()), "not_entitled": sum(recap["Ditolak"].values()),
        "false_accepts": recap["Ditolak"]["Diterima"], "false_rejects": recap["Diterima"]["Ditolak"],
        "confirmed_plates": len(read), "character_errors": character_errors,
        "reference_characters": reference_characters, "cer": cer,
        "exact_plates": exact, "whole_plate_accuracy": exact / len(read) if read else None,
        "displayed": len(latencies), "not_displayed": total - len(latencies),
        "latency_min_ms": latencies[0] if latencies else None,
        "latency_median_ms": median(latencies) if latencies else None,
        "latency_mean_ms": mean(latencies) if latencies else None,
        # Nearest rank, so P95 is a latency some passage actually had.
        "latency_p95_ms": latencies[ceil(len(latencies) * .95) - 1] if latencies else None,
        "latency_max_ms": latencies[-1] if latencies else None,
        "within_limit": within, "within_limit_share": within / total,
        "criteria": criteria, "passed": all(criteria.values()),
    }


def number(value, decimals=0):
    """Indonesian number format, as in the thesis: 2.000 ms, 92,50%."""
    return f"{value:,.{decimals}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def percent(value):
    return "-" if value is None else f"{number(value * 100, 2)}%"


def ms(value):
    return "-" if value is None else f"{number(value)} ms"


def verdict(passed):
    return "LULUS" if passed else "GAGAL"


def table(header, body):
    widths = [max(len(str(cell)) for cell in column) for column in zip(header, *body)]
    return "\n".join(" | ".join(str(cell).ljust(width) for cell, width in zip(line, widths)).rstrip()
                     for line in (header, *body))


def system_outcome(line):
    if line["decision"]:
        return line["decision"]
    if line["passage_id"] is None:
        return "Tidak ada lintasan"
    if line["failure_type"]:
        return f"Kegagalan pengenalan ({line['failure_type']})"
    return f"Tanpa keputusan ({line['status']})"


def format_system_report(report):
    """The report in the order and wording of the thesis's Subbab 4.8 (Tabel 4.12 and 4.13)."""
    n = report["ground_truth_rows"]
    recap = report["recap"]
    out = ["Daftar lintasan", table(
        ["No", "Pelat acuan", "Pelat terkonfirmasi", "Keputusan acuan", "Keputusan sistem", "Latensi"],
        [[l["crossing_order"], l["expected_plate"], l["plate"] or "-", l["expected_decision"],
          system_outcome(l), ms(l["latency_ms"])] for l in report["lines"]])]
    for passage in report["extra_passages"]:
        out.append(f"Lintasan tanpa ground truth: id {passage.id}, pelat {passage.plate or '-'}, "
                   f"keputusan {passage.decision or passage.failure_type or passage.status}")

    out += ["", f"Jumlah lintasan: {report['passages']}; baris ground truth: {n}",
            f"Ketepatan keputusan: {report['correct']} dari {n} lintasan; {percent(report['decision_accuracy'])}",
            f"Cakupan keputusan otomatis: {report['automatic']} dari {n} lintasan; {percent(report['coverage'])}",
            f"Kesalahan penerimaan: {report['false_accepts']} dari {report['not_entitled']} kendaraan tidak berhak",
            f"Kesalahan penolakan: {report['false_rejects']} dari {report['entitled']} kendaraan berhak",
            "", "Tabel 4.12 Rekapitulasi keputusan dan hasil yang tidak tersedia"]
    body = [[label, *recap[wanted].values(), sum(recap[wanted].values())]
            for label, wanted in (("Berhak", "Diterima"), ("Tidak berhak", "Ditolak"))]
    body.append(["Total", *(sum(row[i] for row in body) for i in range(1, 5))])
    out.append(table(["Hak akses acuan", "Diterima otomatis", "Ditolak otomatis",
                      "Manual atau tanpa keputusan", "Total"], body))

    out += ["", "Pembacaan pelat terkonfirmasi",
            f"Pelat terkonfirmasi: {report['confirmed_plates']} dari {n} lintasan; "
            f"kosong: {n - report['confirmed_plates']}",
            f"Kesalahan karakter / karakter acuan: {report['character_errors']} / {report['reference_characters']}",
            f"CER: {percent(report['cer'])}",
            f"Akurasi seluruh pelat: {report['exact_plates']} dari {report['confirmed_plates']}; "
            f"{percent(report['whole_plate_accuracy'])}",
            "", "Tabel 4.13 Hasil pengukuran waktu respons",
            "(t0: frame saat kendaraan melintasi garis pendekatan; t1: keputusan tampil di dashboard)",
            table(["Ukuran", "Hasil aktual"], [
                ["Lintasan dengan waktu lengkap", f"{report['displayed']} dari {n}"],
                ["Minimum dan median", f"{ms(report['latency_min_ms'])} / {ms(report['latency_median_ms'])}"],
                ["Rata-rata dan P95", f"{ms(report['latency_mean_ms'])} / {ms(report['latency_p95_ms'])}"],
                ["Maksimum", ms(report["latency_max_ms"])],
                [f"Lintasan selesai <= {number(LATENCY_LIMIT_MS)} ms",
                 f"{report['within_limit']} dari {n}; {percent(report['within_limit_share'])}"],
                ["Tanpa tampilan atau timeout", report["not_displayed"]]])]

    criteria = report["criteria"]
    out += ["", "Kriteria", table(["Kriteria", "Hasil", "Status"], [
        ["Jumlah lintasan sama dengan ground truth", f"{report['passages']} / {n}",
         verdict(criteria["passage_count"])],
        [f"Ketepatan keputusan >= {number(ACCURACY_TARGET * 100)}%", percent(report["decision_accuracy"]),
         verdict(criteria["decision_accuracy"])],
        [f"CER <= {number(CER_LIMIT * 100)}%", percent(report["cer"]), verdict(criteria["cer"])],
        [f"Setiap lintasan tampil <= {number(LATENCY_LIMIT_MS)} ms", f"{report['within_limit']} dari {n}",
         verdict(criteria["latency"])],
        ["Keseluruhan", "", verdict(report["passed"])]])]
    return "\n".join(out)


def utc(value):
    """A naive time is this laptop's local time; passages store naive UTC."""
    return datetime.fromisoformat(value).astimezone(timezone.utc).replace(tzinfo=None)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m app.evaluation")
    parser.add_argument("mode", choices=["ocr", "threshold", "system"])
    parser.add_argument("csv", help="ocr/threshold: plate readings; system: the run's ground truth")
    parser.add_argument("--from", dest="start", help="system: first crossing time of the run (ISO 8601)")
    parser.add_argument("--to", dest="end", help="system: crossings before this time (default: now)")
    args = parser.parse_args(argv)
    data = rows(args.csv)
    if args.mode == "ocr":
        print(ocr(data))
    elif args.mode == "threshold":
        for threshold in [x/100 for x in range(50, 100, 5)]:
            print(ocr(data, threshold))
    else:
        if not args.start:
            parser.error("system needs --from")
        start = utc(args.start)
        end = utc(args.end) if args.end else datetime.now(timezone.utc).replace(tzinfo=None)
        with SessionLocal() as db:
            passages = db.scalars(select(Passage).where(Passage.crossed_at >= start, Passage.crossed_at < end)
                                  .order_by(Passage.crossed_at, Passage.id)).all()
        print(f"Laporan evaluasi sistem: lintasan dari {start} sampai {end} UTC")
        print(format_system_report(system_report(data, passages)))

if __name__ == "__main__":
    main()
