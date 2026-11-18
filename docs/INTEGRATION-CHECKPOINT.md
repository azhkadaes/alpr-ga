# Integration checkpoint

Updated 2026-11-13. Owner chat: 01a1bf0e-9d84-79d3-94ad-65a2e91261d9.
Prior chat: 01a1be1f-1b2f-7ec1-82c4-1629d9638c3b. Workspace D:/oikn/alpr-ga,
main, existing staged/unstaged changes preserved. No commit/reset/worktree.
User approved implementation after eight decisions; no repeat planning approval.

## Approved scope

Web-app worker: vehicle YOLO -> separate plate YOLO -> PaddleOCR, both GPU.
Two matching distinct captured frames per tracked vehicle, unique leading vote,
selected-frame evidence/confidence/time. One directional virtual approach-line
segment crossing before the physical barrier. Visible current-monitor 500 ms,
secondary 5 s, whitelist 30 s; cancellation and stale-session protection.
Containerized MySQL/API/frontend and native Windows GPU worker. Software checks
separate from model/site qualification. Controller simulated. No live migration,
public deployment, physical gate or reference-repo source changes authorized.

## Implemented and verified

See docs/INTEGRATION-IMPLEMENTATION.md and data/integration-verification/ logs.
65 backend tests passed against disposable MySQL 8.4; 5 React polling tests passed.
2 Chrome tests passed with desktop/tablet/phone/320 px, current/history separation,
light/dark current-panel contrast, mobile navigation and real retry controls.
Native simulated worker -> API/MySQL -> authenticated proxy snapshot and simulated
controller passed, including failure separation, missing-model blocked readiness,
and database/snapshot/session/command persistence after restart.
Torch 2.6.0+cu124 and PaddleGPU 3.3.1/cu118 executed GPU arithmetic in SAME Windows
Python 3.13 process on RTX3050Ti. pip check passed after idna 3.20 reconciliation.
Setup script now installs tested profile. Real model inference is NOT qualified.
Node and Cloudflare production builds passed. Typecheck/format passed; lint has
3 existing React refresh warnings. Production npm audit zero; 7 moderate dev-tool
findings remain. TanStack Start/router/plugin aligned, Vite updated to 8.3.6.
Root error-boundary error prop updated to unknown for current router types.

## Evidence and private resources

Local ignored evidence: data/integration-verification/. Never share/commit its
browser-account.json or any environment file. Task container project:
alpr-verify-1629d9638c3b, dedicated *_test DB, host ports 18000 and 15173.
Private env: C:/Users/ASUS/.codex/visualizations/2026/11/09/01a1be1f-1b2f-7ec1-82c4-1629d9638c3b/integration-audit/container-verify.env.
Baseline of 108 files and original git status: same parent artifact directory,
implementation-baseline/. Never reset checkout from that copy.
Cached Torch wheel copied into data/wheelhouse/. GPU install completed; no
long-running package download needs resuming. Do not restart old sessions.

## Remaining prerequisites

models/plate/best.pt is absent. Official OCR detection/recognition models are now loaded locally.
Need approved plate weights, labeled footage, camera RTSP access and
site-calibrated line. Do not substitute vehicle/QR weights for plate detector.
Overlap tracking needs occlusion/ID-switch/missed/duplicate crossing evaluation.
No offline durable queue; prolonged backend outages need reconciliation.
GPU arithmetic proves runtime only, not model accuracy/throughput or memory fit.
No real production migration, camera latency measurement or hardware activation.

Context Vault: user explicitly chose A (learn), enrolled on 2026-11-09.


## OCR provisioning follow-up, 2026-11-13

Official PP-OCRv5_mobile_det and en_PP-OCRv5_mobile_rec downloaded and copied to
models/ocr/detection and models/ocr/recognition. Local .env plus example configured
with PADDLE_*_MODEL_DIR and PADDLE_*_MODEL_NAME. Adapter/run.py now pass model names
explicitly. scripts/setup-ocr.py reproduces download, hash checks and GPU OCR.
Actual same-process Torch + Paddle OCR recognized synthetic KT 1234 US exactly
(confidence 0.998583). Evidence data/integration-verification/ocr-pretrained.json,
ocr-pretrained.log, ocr-pretrained-input.png. Paddle emitted cuDNN compatibility
warning but inference completed. 22 focused tests passed. Real plate detector,
camera qualification and full model coexistence/memory fit remain unverified.
No running download or external service from this follow-up.
