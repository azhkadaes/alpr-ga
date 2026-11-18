from datetime import datetime, timedelta
import pytest
from app.db.models import Passage
from app.evaluation import format_system_report, main, system_report

START = datetime(2026, 11, 18, 2, 0, 0)


def passage(second, decision="Diterima", plate="KT 1234 US", latency_ms=500, failure_type=None):
    crossed = START + timedelta(seconds=second)
    return Passage(id=second, crossed_at=crossed, decision=decision, plate=plate, failure_type=failure_type,
                   status="failed" if failure_type else "decided",
                   displayed_at=None if latency_ms is None else crossed + timedelta(milliseconds=latency_ms))


def truth(*rows):
    return [{"crossing_order": str(i), "expected_plate": plate, "expected_decision": decision}
            for i, (plate, decision) in enumerate(rows, 1)]


GROUND_TRUTH = truth(("KT 1234 US", "Diterima"), ("KT 9999 AA", "Ditolak"), ("KT 5 B", "Ditolak"))


def test_a_run_matching_the_ground_truth_passes():
    report = system_report(GROUND_TRUTH, [passage(10), passage(20, "Ditolak", "KT 9999 AA"),
                                          passage(30, "Ditolak", "KT 5 B")])
    assert report["decision_accuracy"] == 1 and report["coverage"] == 1
    assert report["cer"] == 0 and report["whole_plate_accuracy"] == 1
    assert report["within_limit_share"] == 1
    assert report["criteria"] == {"passage_count": True, "decision_accuracy": True, "cer": True, "latency": True}
    assert report["passed"]


def test_passages_pair_with_ground_truth_in_crossing_order():
    # Handed over out of order, and the ground truth file is not sorted either.
    rows = [GROUND_TRUTH[2], GROUND_TRUTH[0], GROUND_TRUTH[1]]
    report = system_report(rows, [passage(30, "Ditolak", "KT 5 B"), passage(10),
                                  passage(20, "Ditolak", "KT 9999 AA")])
    assert [(l["crossing_order"], l["passage_id"]) for l in report["lines"]] == [(1, 10), (2, 20), (3, 30)]
    assert report["correct"] == 3


@pytest.mark.parametrize("seconds", [[10, 20], [10, 20, 30, 40]])
def test_a_passage_count_different_from_the_ground_truth_fails_the_run(seconds):
    report = system_report(GROUND_TRUTH, [passage(s, "Ditolak" if s != 10 else "Diterima") for s in seconds])
    assert report["passages"] == len(seconds) and report["ground_truth_rows"] == 3
    assert not report["criteria"]["passage_count"] and not report["passed"]
    if len(seconds) < 3:
        # The crossing without a passage is a wrong decision and a passage never displayed.
        assert report["lines"][2]["passage_id"] is None
        assert report["decision_accuracy"] == 2/3 and report["within_limit"] == 2
    else:
        assert [p.id for p in report["extra_passages"]] == [40]


def test_false_rejects_false_accepts_and_recognition_failures_are_counted_apart():
    rows = truth(("KT 1234 US", "Diterima"), ("KT 1 A", "Diterima"), ("KT 9999 AA", "Ditolak"),
                 ("KT 5 B", "Ditolak"))
    report = system_report(rows, [passage(10, "Ditolak"), passage(20, None, None, None, "TIMED_OUT"),
                                  passage(30, "Diterima", "KT 9999 AA"), passage(40, "Ditolak", "KT 5 B")])
    assert report["false_rejects"] == 1 and report["entitled"] == 2
    assert report["false_accepts"] == 1 and report["not_entitled"] == 2
    assert report["recap"] == {"Diterima": {"Diterima": 0, "Ditolak": 1, None: 1},
                               "Ditolak": {"Diterima": 1, "Ditolak": 1, None: 0}}
    assert report["correct"] == 1 and report["decision_accuracy"] == 1/4
    assert report["automatic"] == 3 and report["coverage"] == 3/4
    assert not report["criteria"]["decision_accuracy"]


def test_a_low_confidence_passage_is_a_recognition_failure_not_a_rejection():
    rows = truth(("KT 1234 US", "Diterima"), ("KT 9999 AA", "Ditolak"))
    report = system_report(rows, [passage(10, None, "KT 1234 US", None, "LOW_CONFIDENCE"),
                                  passage(20, None, "KT 9999 AB", None, "LOW_CONFIDENCE")])
    assert report["recap"] == {"Diterima": {"Diterima": 0, "Ditolak": 0, None: 1},
                               "Ditolak": {"Diterima": 0, "Ditolak": 0, None: 1}}
    assert (report["correct"], report["automatic"], report["false_rejects"]) == (0, 0, 0)
    # The officer still saw a confirmed plate, so its reading counts in the CER.
    assert report["confirmed_plates"] == 2 and report["character_errors"] == 1
    assert format_system_report(report).count("Kegagalan pengenalan (LOW_CONFIDENCE)") == 2


def test_latency_runs_from_line_crossing_to_display():
    rows = truth(*[("KT 1234 US", "Diterima")] * 5)
    report = system_report(rows, [passage(s, latency_ms=ms) for s, ms in
                                  [(10, 900), (20, 310), (30, 1200), (40, 450), (50, 2100)]])
    assert report["latency_min_ms"] == 310
    assert report["latency_median_ms"] == 900
    assert report["latency_mean_ms"] == 992
    assert report["latency_p95_ms"] == 2100
    assert report["latency_max_ms"] == 2100
    # One passage over the limit fails the run even though the mean is within it.
    assert report["within_limit"] == 4 and not report["criteria"]["latency"]


def test_a_passage_never_displayed_counts_as_a_latency_miss():
    report = system_report(GROUND_TRUTH, [passage(10), passage(20, "Ditolak", "KT 9999 AA", latency_ms=None),
                                          passage(30, "Ditolak", "KT 5 B")])
    assert report["displayed"] == 2 and report["not_displayed"] == 1
    assert report["within_limit_share"] == 2/3
    assert report["latency_max_ms"] == 500
    assert not report["criteria"]["latency"] and not report["passed"]


def test_cer_covers_only_confirmed_plates():
    report = system_report(GROUND_TRUTH, [passage(10, plate="KT 1234 UU"),
                                          passage(20, None, None, None, "NO_PLATE"),
                                          passage(30, "Ditolak", "kt5b")])
    assert report["confirmed_plates"] == 2
    assert report["character_errors"] == 1 and report["reference_characters"] == 12
    assert report["cer"] == 1/12
    assert report["exact_plates"] == 1 and report["whole_plate_accuracy"] == 1/2
    assert report["criteria"]["cer"]
    assert not system_report(GROUND_TRUTH, [])["criteria"]["cer"]


@pytest.mark.parametrize("rows", [[], truth(("KT 1 A", "Manual")), truth(("", "Ditolak")),
                                  truth(("KT 1 A", "Ditolak"), ("KT 2 A", "Ditolak"))[:1] * 2,
                                  [{"crossing_order": "1", "expected_plate": "KT 1 A"}]])
def test_unusable_ground_truth_is_rejected(rows):
    with pytest.raises(ValueError):
        system_report(rows, [])


def test_a_display_before_the_crossing_is_rejected():
    with pytest.raises(ValueError):
        system_report(truth(("KT 1234 US", "Diterima")), [passage(10, latency_ms=-1)])


def test_ocr_and_threshold_modes_still_read_csv(tmp_path, capsys):
    path = tmp_path / "readings.csv"
    path.write_text("ground_truth,prediction,confidence\nKT 1234 US,KT1234US,0.9\nKT 1 A,KT 7 A,0.6\n")
    main(["ocr", str(path)])
    assert capsys.readouterr().out.strip() == str(
        {"threshold": 0, "cer": 1/12, "exact_plate_accuracy": 0.5, "coverage": 1.0})
    main(["threshold", str(path)])
    assert len(capsys.readouterr().out.strip().splitlines()) == 10


def test_system_report_reads_one_run_from_the_database(system, tmp_path, capsys):
    from app.db.session import SessionLocal
    run = [passage(10), passage(20, "Ditolak", "KT 9999 AA", latency_ms=1500),
           passage(30, None, None, None, "TIMED_OUT"), passage(40, "Ditolak", "KT 5 B", latency_ms=2300)]
    earlier_run = passage(-3600)
    with SessionLocal() as db:
        for p in [*run, earlier_run]:
            db.add(Passage(device_id="worker-01", camera_id="CAM-01", client_passage_id=str(p.crossed_at),
                           crossed_at=p.crossed_at, status=p.status, plate=p.plate, decision=p.decision,
                           failure_type=p.failure_type, displayed_at=p.displayed_at))
        db.commit()
    path = tmp_path / "ground-truth.csv"
    path.write_text("crossing_order,expected_plate,expected_decision\n1,KT 1234 US,Diterima\n"
                    "2,KT 9999 AA,Ditolak\n3,KT 1 A,Diterima\n4,KT 5 B,Ditolak\n")
    # Times without an offset are local time; this one is explicit so the test runs in any timezone.
    main(["system", str(path), "--from", "2026-11-18T02:00:00+00:00", "--to", "2026-11-18T03:00:00+00:00"])
    out = capsys.readouterr().out
    print(out)
    assert "Jumlah lintasan: 4; baris ground truth: 4" in out
    assert "Ketepatan keputusan: 3 dari 4 lintasan; 75,00%" in out
    assert "Kegagalan pengenalan (TIMED_OUT)" in out
    assert "Kesalahan penolakan: 0 dari 2 kendaraan berhak" in out
    assert "500 ms / 1.500 ms" in out
    assert "2 dari 4; 50,00%" in out
    overall = out.rstrip().splitlines()[-1]
    assert overall.startswith("Keseluruhan") and overall.endswith("GAGAL")
