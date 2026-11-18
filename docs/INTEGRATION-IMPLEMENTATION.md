# Approved integration work

Approved 2026-11-09. Implementation is in `alpr-ga`; the reference project owns training/evaluation assets.

| Decision | Approved behavior |
| --- | --- |
| Recognition | Vehicle crop -> YOLO plate detector -> plate crop -> PaddleOCR |
| Execution | YOLO and PaddleOCR on GPU; no automatic CPU fallback |
| Confirmation | Two matching normalized readings from distinct frames of the same tracked vehicle |
| Trigger | One event per directional virtual approach-line crossing, before the physical barrier |
| Dashboard | Current passage every 500 ms while visible; slower independent secondary resources |
| Startup | Containerized MySQL/API/frontend; native Windows GPU worker |
| Acceptance | Controlled software/container verification first, real-model/site qualification separately |

## Implementation and evidence

- Implemented: vehicle tracking, directional segment crossing, distinct-frame
  consensus, OCR line selection, selected evidence and failed-attempt publication.
- Implemented: recognition-context migration `0009`, API confirmation enforcement,
  current passage, worker-scoped configuration and typed readiness heartbeats.
- Implemented: independent visible-page polling, cancellation/session guards,
  current/history labels, section retries and snapshot retries.
- Implemented: containerized MySQL/migration/API/Node frontend, production API
  proxy, persistent data/snapshot volumes and configurable localhost host ports.
- Implemented: full-denominator evaluation, false-authorization counts/rate,
  latency coverage and p50/p95; Windows setup and qualification instructions.

## Verification evidence

Software/container checks performed 2026-11-09 and resumed 2026-11-13. Evidence
is local under `data/integration-verification/` (ignored by Git); credentials in
that directory are private synthetic test credentials and must never be shared.

| Check | Actual result | Evidence |
| --- | --- | --- |
| Backend and disposable MySQL 8.4 | 65 passed, no skips; one dependency deprecation warning | `backend-tests.log` |
| React polling integration | 5 passed; cadence, slow/failed sections, retries, cancellation, stale responses, expired sessions | `frontend-tests.log` |
| Chrome production integration | 2 passed; 1440/768/390/320 px, light/dark current-panel text contrast, mobile navigation, logs/whitelist, image/section/monitor retries and keyboard image retry | `browser-tests.log`, `monitor-*.png` |
| Native simulated worker and actual API/MySQL | Passed two-frame publication, authenticated snapshot proxy, simulated controller, new-failure/history separation, blocked startup and restart persistence | `stack-acceptance.log` |
| GPU arithmetic in same Windows process | Torch 2.6.0+cu124 and PaddleGPU 3.3.1/cu118 both executed on RTX 3050 Ti; Python 3.13 | `gpu-runtime.json` |
| Worker dependency consistency | `pip check`: no broken requirements after reconciling idna 3.20 | `worker-repair.log`; checked command result |
| Frontend builds | Node-server and default Cloudflare passed after TanStack package alignment and Vite 8.3.6 update | `frontend-node-build.log`, `frontend-cloudflare-build.log` |
| Production dependency audit | Zero reported production vulnerabilities; seven moderate development-tool findings remain | `npm-runtime-audit.json`; lock/install output |

The GPU check uses arithmetic tensors, not model inference. The browser tests
use synthetic database records and controlled error responses, not a live camera.
They cover the changed flows; they are not a whole-application accessibility audit.
Lint has three existing React refresh warnings. No live database was migrated,
no changes were committed/pushed, and no physical gate was activated.

## Operating and acceptance limits

Use `WINDOWS_RUNBOOK.md` for container startup, provisioning, calibration and
native worker setup. `scripts/setup-worker.ps1` installs the tested runtime
profile and requires a successful same-process GPU check. It reconciles package
dependencies after the separate official Paddle index install.

The overlap tracker requires footage qualification for occlusion and identity
switches. Identity is not durable across worker restarts. Bounded HTTP retries
do not provide an offline queue; prolonged API outages require reconciliation.
The 500 ms refresh is polling cadence, not a measured capture-to-display SLA.

Historical detection context remains unknown. Existing records are not backfilled with invented confirmation.
The configured plate checkpoint, labeled evaluation footage, camera access and calibrated line remain prerequisites for real recognition qualification. Official pretrained OCR files are now provisioned locally.
Physical gate verification remains outside the simulated-controller checks.


## Pretrained OCR loaded, 2026-11-13

User requested pretrained OCR provisioning. Downloaded official
`PP-OCRv5_mobile_det` and `en_PP-OCRv5_mobile_rec` through PaddleX's official BOS
model source, then copied them to ignored `models/ocr/detection` and
`models/ocr/recognition`. The local worker environment and its example now name
both models explicitly so local model metadata matches the selected pipeline.
Use `scripts/setup-ocr.py` to reproduce provisioning and the GPU check.

Actual GPU model inference in the same process as Torch read the synthetic
`KT 1234 US` image exactly, confidence 0.9985831379890442. Evidence:
`data/integration-verification/ocr-pretrained.json` includes file SHA-256 hashes,
model readings and runtime versions; `ocr-pretrained-input.png` is the synthetic
input; `ocr-pretrained.log` records the download/load. Paddle printed a cuDNN
compatibility warning during loading; this test nevertheless completed GPU
inference successfully. Real-camera/model coexistence and sustained operation
still need qualification. This result does not measure plate-detector accuracy,
real plate OCR accuracy, or full-pipeline GPU memory use.

Focused worker/preflight/parsing/tracking/publication tests: 22 passed after the
model-name integration. Local `.env` OCR settings updated without changing other
credentials/configuration. No camera, database, controller or gate was started.
