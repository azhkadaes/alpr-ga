# Research evaluation

Real-model acceptance remains pending until trained weights and labeled datasets are supplied.

1. Freeze model weights, model version, dataset split, camera position, NVIDIA GPU, driver/CUDA versions, and application configuration.
2. Run YOLO validation on the held-out test set. Record precision, recall, F1, and mAP@50; each target is at least 0.85.
3. On the validation split, export `ground_truth,prediction,confidence`. Evaluate candidate confidence thresholds with `python -m app.evaluation threshold validation.csv`. Choose the lowest-risk threshold that meets the research criteria, update `OCR_CONFIDENCE_THRESHOLD` and the API contract, and freeze it before test evaluation.
4. Run `python -m app.evaluation ocr test.csv`; target CER is at most 10%.
5. Run `python -m app.evaluation system system-events.csv`; access-decision accuracy must be at least 90%, and capture-to-dashboard latency must be at most 2,000 ms.
6. Report unreadable/rejected plates as outcomes; do not remove them from denominators.
7. Conduct UAT with signed-in accounts using active, inactive, unknown, low-confidence, OCR-failure, worker-disconnect, and controller-failure scenarios.

Expected CSV columns:

- OCR: `ground_truth,prediction,confidence`
- System: `expected_decision,actual_decision,captured_at,displayed_at`

Include **one row per labeled physical crossing**, including missed, unreadable,
ambiguous, timed-out and unconfirmed attempts. Use `Diterima`/`Ditolak` for ground
truth; use a descriptive failure label or blank actual decision where automatic
decision is unavailable. Leave `displayed_at` blank for a missing dashboard
outcome. Capture/display timestamps must include timezones and cannot imply
negative latency. Do not fabricate missing rows or timestamps.

The system report separates decision coverage from accuracy across all rows,
and reports false authorizations and their rate among expected-denied crossings.
It also reports latency coverage, mean, nearest-rank p50/p95, maximum and the
fraction of **all** crossings displayed within 2,000 ms. Missing displays count
against that fraction. Empty distributions and an absent denied population
return null rather than a misleading zero. Threshold-filtered OCR metrics are
conditional; always include threshold zero to show full coverage.

Simulation validates software contracts only. Real qualification must freeze
both model hashes, local OCR model directories, runtime versions, camera/line
configuration and held-out footage. Report ID switches, duplicate/missed
crossings and false authorization separately from OCR accuracy. A GPU arithmetic
check establishes runtime execution, not real-model throughput or recognition.
