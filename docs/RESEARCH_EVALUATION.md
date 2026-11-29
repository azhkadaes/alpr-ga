# Research evaluation

Real-model acceptance remains pending until trained weights and labeled datasets are supplied.

1. Freeze model weights, model version, dataset split, camera position, NVIDIA GPU, driver/CUDA versions, and application configuration.
2. Run `python training/evaluate.py --weights models/vehicle/best.pt --split test --device 0` from the repository root after `python training/get_dataset.py`. Record precision, recall, F1, mAP@50 and mAP@50-95; the target for the first four is at least 0.85. Checkpoints are compared on the test split (highest mAP@50, mAP@50-95 as tie-break), so it is also the selection split. `--area-r2` adds the R² of matched box areas, an extra diagnostic the thesis does not report.
3. On the validation split, export `ground_truth,prediction,confidence`. Evaluate candidate confidence thresholds with `python -m app.evaluation threshold validation.csv`. Choose the lowest-risk threshold that meets the research criteria, update `OCR_CONFIDENCE_THRESHOLD` in the API settings, and freeze it before test evaluation.
4. Run `python -m app.evaluation ocr test.csv`; target CER is at most 10%.
5. Run the system and produce the system report for that run (below); decision accuracy must be at least 90%, CER of the confirmed plates at most 10%, and every passage must be displayed within 2,000 ms.
6. Report unreadable/rejected plates as outcomes; do not remove them from denominators.
7. Conduct UAT with signed-in accounts using active, inactive, unknown, low-confidence, OCR-failure, worker-disconnect, and controller-failure scenarios.

OCR CSV columns: `ground_truth,prediction,confidence`. Threshold-filtered OCR
metrics are conditional; always include threshold zero to show full coverage.

## System report

```
python -m app.evaluation system ground-truth.csv --from 2026-11-18T10:00:00 --to 2026-11-18T10:05:00
```

Run it from `apps/backend`. It reads `DATABASE_URL` like the rest of the
backend and prints the report for one run.

**A run** is every passage whose approach-line crossing (`crossed_at`) falls in
`[--from, --to)`. `--to` defaults to now. A time without an offset is this
laptop's local time; one with an offset (`+08:00`, `Z`) is taken as written. The
prototype has one camera, so the window alone selects the run: leave a gap
between runs, or start the window just before the clip is played.

**The ground-truth file** is a UTF-8 CSV with one row per physical crossing of
the run:

| Column | Meaning |
| --- | --- |
| `crossing_order` | 1, 2, 3, … in the order the vehicles cross the approach line |
| `expected_plate` | The plate as read by eye, for example `KT 1234 US`; spacing and case do not matter |
| `expected_decision` | `Diterima` or `Ditolak`: the access decision the vehicle should get from the whitelist at test time |

Other columns are ignored, so notes can sit next to each row. Every crossing
has a row, including vehicles the system is expected to miss or fail to read;
do not leave rows out or invent them.

**Pairing.** The run's passages are sorted by `crossed_at` and paired with the
ground-truth rows in crossing order: the first passage with row 1, and so on.
If the run has a different number of passages than the file has rows, the
report shows both counts and the run fails; a missing passage leaves its row
without a decision or display, and an extra passage is listed separately.
Because pairing is by position, a missed or doubled passage also shifts every
later pair, so fix the count before reading the other numbers.

**Passage latency** is `displayed_at − crossed_at` in milliseconds: from the
frame in which the vehicle crosses the approach line to the dashboard reporting
the passage as displayed ([ADR 0001](adr/0001-passage-latency-starts-at-line-crossing.md)).
The worker, API and browser share this laptop's clock. A display before the
crossing is bad data and stops the report.

The report follows Subbab 4.8 of the thesis and is printed in Indonesian:

1. **Daftar lintasan**: one line per ground-truth row with the expected plate,
   the confirmed plate, the expected and actual decision (or the recognition
   failure) and the passage latency. This is the per-passage evidence the
   thesis asks for.
2. **Ketepatan keputusan** (Persamaan 3.6): correct automatic decisions over
   all ground-truth rows. A recognition failure, an undecided or missing
   passage is wrong.
3. **Cakupan keputusan otomatis**: passages with an automatic decision over all
   ground-truth rows.
4. **Kesalahan penerimaan** (false accepts: expected Ditolak, got Diterima) out
   of the vehicles not entitled to enter, and **kesalahan penolakan** (false
   rejects: expected Diterima, got Ditolak) out of the vehicles entitled to
   enter. A recognition failure, including a plate read below the OCR
   confidence threshold, is neither; it is counted under _Manual atau tanpa
   keputusan_.
5. **Tabel 4.12**: expected access (Berhak, Tidak berhak) against Diterima
   otomatis, Ditolak otomatis, and Manual atau tanpa keputusan.
6. **Pembacaan pelat terkonfirmasi**: CER (Persamaan 3.4) and whole-plate
   accuracy (Persamaan 3.5) over the passages that have a confirmed plate,
   compared after removing spaces and upper-casing. A low-confidence recognition
   failure still has its confirmed plate, so it is in the CER. Passages without a
   confirmed plate are counted as _kosong_ and are not in the CER; they already
   count against accuracy and coverage.
7. **Tabel 4.13**: passages with a complete latency, latency minimum, median,
   mean, P95 (nearest rank, so it is a latency some passage had) and maximum,
   the passages displayed within 2,000 ms out of **all** ground-truth rows, and
   the passages never displayed. A passage never displayed counts as a miss;
   recognition failures are never marked displayed, so they are misses too.
8. **Kriteria**: LULUS or GAGAL for the passage count, decision accuracy
   ≥ 90%, CER ≤ 10%, and every passage displayed within 2,000 ms, then overall.
   The run passes only when all four pass. Detector precision, recall, F1 and
   mAP@50 are not part of it.

Simulation validates software contracts only. Real qualification must freeze
both models' pinned revisions (`MODEL_VERSION`), local OCR model directories, runtime versions, camera/line
configuration and held-out footage. Report ID switches, duplicate/missed
crossings and false accepts separately from OCR accuracy. A GPU arithmetic
check establishes runtime execution, not real-model throughput or recognition.
