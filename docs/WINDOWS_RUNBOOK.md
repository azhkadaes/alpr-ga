# Windows development and operation

## Prerequisites

Install Python 3.13 for the native worker profile, Node.js 22.14+, Git, Docker
Desktop, and an NVIDIA driver compatible with both GPU runtimes. The containers
use MySQL 8.4 and Python 3.12 for the API. GPU worker dependencies remain native
on Windows. Both engines must execute on GPU in the same process.

## Configure

Copy `apps/backend/.env.example` to `apps/backend/.env`. The API, worker, and
controller resolve that file regardless of the current working directory. Keep
real passwords, device keys, RTSP credentials, and weights outside Git.
`CCTV_SOURCE` is the camera, read only by the native inference worker: an RTSP
(or HTTP) stream URL, or a video file. The example points at the stand-in clip,
`data/standin/clip.mp4`; a relative file path resolves from the repository root.
For local inference, place approved weights at repository-root
`models/vehicle/best.pt` and `models/plate/best.pt`. The `models/` directory is
ignored by Git. Worker model paths resolve relative to the repository root even
when the worker starts from another directory.

## Containerized application

From the repository root, copy `docker/.env.example` to `docker/.env`, set unique
URL-safe database passwords and the allowed browser origin, then run:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml up --build -d frontend
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli bootstrap --username operator
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli device --device-id worker-01 --kind inference_worker
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli device --device-id controller-01 --kind gate_controller
```

Open `http://localhost:5173`. Database health, the one-shot migration, API
readiness, and frontend startup run in that order. `BACKEND_PORT` and
`FRONTEND_PORT` change host ports when needed; update `ALLOWED_ORIGINS` to match.
The production Node server proxies `/api/` to the backend internally, including
session cookies and authenticated snapshots. The database is not host-published.
Named volumes retain MySQL data and snapshots across ordinary restarts. Back up
both before any real upgrade. Removing volumes destroys their data.

Never point acceptance tests at a live database.

For a disposable MySQL test run, use a separate Compose project and private test
environment file with `MYSQL_DATABASE` ending in `_test`:

```powershell
docker compose -p alpr-verification --env-file PATH_TO_PRIVATE_TEST_ENV -f docker/docker-compose.yml --profile test up --build --abort-on-container-exit --exit-code-from backend-tests backend-tests
```

## Database and API

From PowerShell at the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r apps/backend/requirements.txt
$env:PYTHONPATH = "apps/backend"
alembic -c apps/backend/alembic.ini upgrade head
python -m app.cli bootstrap --username operator
python -m app.cli device --device-id worker-01 --kind inference_worker
python -m app.cli device --device-id controller-01 --kind gate_controller
uvicorn app.main:app --app-dir apps/backend --host 127.0.0.1 --port 8000
```

`bootstrap` creates an Admin by default, or accepts `--role security_officer`.
To change the role of an existing account, use `set-role`; it does not create
accounts, and it revokes that account's existing sessions:

```powershell
python -m app.cli set-role --username EXISTING_USERNAME --role admin
```

The schema is a single initial migration. A database created before it existed
can't be upgraded: back up anything worth keeping (such as whitelist entries),
then drop and recreate the database before running `alembic upgrade head`.

Store the two one-time device keys securely in the worker/controller environment.
Running `device` again for an existing device issues a new key and the old key
stops working. Accounts, roles and device keys are managed only with this CLI;
the API has no account or device management endpoints. Production cookies
require HTTPS and `COOKIE_SECURE=true`.

## Frontend

```powershell
npm.cmd install --prefix apps/frontend
npm.cmd --prefix apps/frontend run dev
```

The development proxy sends `/api` to `VITE_API_PROXY_TARGET`, defaulting to `http://127.0.0.1:8000`.

## Simulated integration

Add `WORKER_API_KEY` and `CONTROLLER_API_KEY` to the process environment, then run:

```powershell
$env:PYTHONPATH = "apps/backend"
python -m app.worker.run --adapter simulated
python -m app.worker.controller
```

Use `--once` for one simulated passage and `--failure PLATE_UNREADABLE --once` (or `NO_PLATE_FOUND`) for a recognition failure that needs manual verification. `--confidence 0.5 --once` publishes a confirmed plate below the OCR confidence threshold, which the API turns into a `LOW_CONFIDENCE` recognition failure. Simulation is visibly labeled and does not represent measured model performance.

## Real inference

Use `scripts/setup-worker.ps1` to create the isolated `.venv-worker`, install
the explicit GPU wheels and worker dependencies, and execute the same-process
GPU check. A successful install or compiled-CUDA flag alone is insufficient.

The script installs this tested runtime profile:

- Python 3.13
- `torch==2.6.0` and `torchvision==0.21.0` from the CUDA 12.4 PyTorch index
- `paddlepaddle-gpu==3.3.1` from the CUDA 11.8 Paddle index
- `apps/backend/requirements-worker.txt`, then `idna>=3.18`, because the
  separate Paddle index install otherwise leaves `pip check` failing

On 2026-11-09 both engines ran GPU arithmetic in the same Windows process on
this laptop's NVIDIA GeForce RTX 3050 Ti Laptop GPU (4 GB, compute capability
8.6, driver CUDA API 12.5). That proves the runtime only. It does not show that
the vehicle detector, plate detector and OCR fit in 4 GB together, or how fast
they run. Paddle prints a cuDNN compatibility warning while loading; inference
still completes.

Set `CCTV_SOURCE`, `VEHICLE_WEIGHTS`, `PLATE_WEIGHTS`, and a non-simulated
`MODEL_VERSION`. Supply existing local PaddleOCR detection and recognition model
directories through `PADDLE_DET_MODEL_DIR` and `PADDLE_REC_MODEL_DIR`. The plate
checkpoint must be a plate detector with a class matching `PLATE_CLASS_NAMES`;
vehicle or QR weights cannot substitute for it. The vehicle checkpoint must
contain `mobil`, `motor`, `truk`, and `bis` classes.

To provision the official pretrained OCR profile after installing worker dependencies:

```powershell
.\.venv-worker\Scripts\python.exe scripts/setup-ocr.py
```

This downloads `PP-OCRv5_mobile_det` and `en_PP-OCRv5_mobile_rec` from the official
model host, copies them to `models/ocr/detection` and `models/ocr/recognition`,
and runs a synthetic plate OCR check on GPU in the same process as Torch.
It saves model file hashes and readings in the ignored
`data/integration-verification/ocr-pretrained.json`. Existing differing model
files are preserved and cause setup to stop. Set `PADDLE_DET_MODEL_NAME` and
`PADDLE_REC_MODEL_NAME` to these names, respectively. Real worker startup loads
these local files; it does not download models or send camera images to a service.
The synthetic check is not a real-camera accuracy measurement.

Calibrate the normalized virtual line **before the physical barrier** in the
actual camera scene. For example only, this vertical center line permits
left-to-right movement:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-id CAM-01 --line 0.5 0 0.5 1 --direction positive_to_negative
```

Changing endpoint order reverses the signed sides. Test entry/exit movements
with labeled footage before use. The example is not site calibration. Run:

```powershell
$env:PYTHONPATH = "D:\oikn\alpr-ga\apps\backend"
.\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real
```

The real adapter refuses to start without both weight files and NVIDIA support
in PyTorch and Paddle. It loads the models once, runs each of them once before
reading the camera (their first call takes over ten seconds on this
laptop), and keeps only the latest frame: frames that arrive while the models
are busy are dropped, never queued. A stream is read as fast as the camera sends
it. A video file is played at its own frame rate and starts again when it ends,
like a camera that never stops; vehicle tracking starts afresh with each play,
so a vehicle at the end of the file is never joined to one at its start. A
passage's crossing time is the capture time of the frame in which the worker
saw the vehicle past the approach line (ADR 0001); for a file, that is when the
frame was played.
Vehicle detection, plate detection, OCR recognition, and final acceptance use
separate environment thresholds. The worker stores the plate detector threshold
and original OCR text with each observation. A plate starts with its region
letters, so when OCR reads a separate leading group of digits that resemble
letters (`8 2082 TKE`), the plate is read with the letters (`B 2082 TKE`); the
original OCR text is kept.
The vehicle detector suppresses overlapping boxes across classes, because it
often labels one vehicle both `truk` and `bis`. The worker associates detections
by bounding-box overlap whatever their label (the label can change from frame to
frame) and gives a passage the label of the vehicle's most confident box. A box
needs `VEHICLE_DETECTION_CONFIDENCE_THRESHOLD` (0.25) to start a track, but a
box down to 0.1 continues one, because the detector's confidence in a vehicle it
already follows dips in some frames. A track seen in only one frame is dropped
when it is next missed, so a stray box cannot wait and take over the next
vehicle. The worker reads the plate of each tracked vehicle at most every 200 ms,
all plates of a frame in one plate-detector call, and retains at most six
readings from the last 1.5 s before the crossing. With all three models on this
laptop's GPU it processes about 5 to 7 frames a second on mains power, fewer
when many vehicles are in view; on battery in the silent power scheme it drops
to about 3 and passages are missed. Two matching normalized plates from
**distinct captured frames** are mandatory. Ties, single readings and unusable
crops require manual review.
One passage is started on the configured directional segment crossing. The
selected observation supplies the uploaded evidence, OCR text, timestamp and
confidence values. Failed attempts retain available evidence separately.
The overlap tracker is a prototype association method; occlusion, missed
detections and identity switches require real-footage qualification. It is not
a durable identity across worker restarts. Publishing uses bounded retries;
there is no offline passage queue, so a prolonged API outage requires manual
reconciliation. Never assume all crossings were recorded while disconnected.
The minimum crop size and sharpness checks are conservative starting values and
need validation on real camera samples.

## Stand-in clip

Until real gate footage exists, the demo uses a stand-in clip in the ignored
`data/standin/` folder:

- `data/standin/clip.mp4`: 1920×1080, 29.97 fps, 441 frames (14.7 s), H.264.
  SHA-256 `6406D44872D8E81164B21F22940F8A7FFBE1E7EEBB933CECA6FDD4A6408F445C`.
- `data/standin/ground-truth.csv`: the clip's passages in crossing order with
  their expected plates (`crossing_order,expected_plate`).
- `data/standin/source/pexels-3637915-uhd.mp4`: the unmodified download,
  3840×2160, 29.97 fps, 68.1 s. SHA-256
  `D3AEAD581716362E1877FE566D1C07AF820092D79979499A7E2EB57DD4007F72`.

Source: "Traffic flow in the street of Indonesia" by Tom Fisk, Pexels video
3637915, https://www.pexels.com/video/traffic-flow-in-the-street-of-indonesia-3637915/,
downloaded through https://www.pexels.com/download/video/3637915/.
Licence: the Pexels License (https://www.pexels.com/license/): "All photos and
videos on Pexels are free to use", "Attribution is not required" and "You can
modify the photos and videos from Pexels". It forbids redistributing the video
on other stock platforms, so keep the files out of Git and do not republish them.

The clip is source frames 1582–2022 (52.8 s to 67.5 s), cut to the pixel
window x 1000–2919, y 600–1679 without scaling and re-encoded with OpenCV. The
cut keeps the plates at their recorded size while the worker can decode at real
speed; the 4K source decodes at only about 20 fps on this laptop. It starts
after a motorcyclist whose front plate is hidden has passed and ends before
another approaching motorcyclist reaches the line. The elevated camera looks
along a two-way road; vehicles approaching the camera move down the frame.
Three cars approach and pass a horizontal approach line at y = 0.65 of the
frame:

| Crossing order | Expected plate | Approximate crossing time in the clip |
| --- | --- | --- |
| 1 | B 1020 ZFN | 0.9 s |
| 2 | B 2082 TKE | 4.4 s |
| 3 | B 1134 RFW | 14.4 s |

The plates were read by eye from full-resolution frames. Everything else in the
clip leaves the camera (motorcycles, a green angkot) or never reaches that line.
Calibrate the approach line for this clip with `camera-config` as a line from
(0.1, 0.65) to (0.85, 0.65); vehicles moving down the frame cross it from the
negative to the positive side. Stopping the line short of the right edge
keeps out a motorcycle parked there, whose box straddles y = 0.65 and would
otherwise produce false crossings. Check the passage count against the
ground-truth file.

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-id CAM-01 --line 0.1 0.65 0.85 0.65 --direction negative_to_positive
```

The third car crosses only 0.3 s before the clip ends, so the worker must
process a frame of it past the line in that time, before the clip restarts and
tracking starts afresh.

Check that the vehicle detector, the plate detector and PaddleOCR run together
on the GPU on this clip (it needs the real model settings in `apps/backend/.env`):

```powershell
$env:PYTHONPATH = "apps/backend"
.\.venv-worker\Scripts\python.exe -m app.worker.gpu_check --clip data/standin/clip.mp4
```

It prints the plates read every 0.2 s, the peak GPU memory of each runtime, and
the whole-GPU memory seen by `nvidia-smi`. The last measured result is in
`docs/MODEL_CHECKPOINTS.md`.

## Simulated gate semantics

The controller polls short-lived commands, acknowledges them, and marks them executed. It prints `SIMULATED opening`; it does not connect to physical hardware. Replayed or historical decisions never create commands.

## Verification

```powershell
$env:ALPR_TEST_DATABASE_URL = "mysql+pymysql://test-user:test-password@127.0.0.1:3306/alpr_test"
cd apps/backend
..\..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\..\.venv\Scripts\python.exe -m pytest -q
cd ../frontend
npm.cmd run typecheck
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

The test database name must end in `_test`. Tests refuse other database names.

Frontend monitor tests use React/jsdom; they and the access log tests drive the
real HTTP adapter with controlled responses. For Chrome integration tests against an isolated
synthetic stack, set `ALPR_BROWSER_URL` and `ALPR_BROWSER_ACCOUNT_FILE` (a
private JSON file with `username` and `password`), then run
`npm.cmd run test:browser`. The fixture must include an unreadable newest
passage with its snapshot, an earlier successful result, and the synthetic
whitelist row named in the test. The test also filters the access log to the
recognition failures and opens the unreadable passage's snapshot. These tests do not measure model
accuracy or camera latency.
