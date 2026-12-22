# Windows development and operation

To run the whole system on the stand-in clip and produce a passing system
report, follow the [demo procedure](#demo-procedure). The sections before it
describe each part in more detail. To turn the real worker on or off on its
own, see [Start and stop the worker](#start-and-stop-the-worker).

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
`NVR_SOURCE` is an optional second camera source, the NVR's RTSP stream; see
[Switch between the clip and the NVR](#switch-between-the-clip-and-the-nvr).
`WEBCAM_SOURCE` is an optional third, a webcam on the worker's computer; see
[Read the laptop's webcam](#read-the-laptops-webcam).
For local inference, `scripts/setup-worker.ps1` downloads the weights to
repository-root `models/vehicle/best.pt` and `models/plate/best.pt` at the
revisions in [the model checkpoint register](MODEL_CHECKPOINTS.md); a computer
without access to the private Hugging Face repository gets them copied there
instead. The `models/` directory is ignored by Git. Worker model paths resolve relative to the repository root even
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

Afterwards, start Docker Desktop and the stack with the script below. Add
`-Build` after pulling code changes:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start-docker.ps1
```

Docker Desktop can fail to start with "An unexpected error occurred" when Windows
refuses to delete the Unix socket files Docker left behind (`dockerInference` or
`engine.sock`: "The file cannot be accessed by the system"). The script first
deletes those leftover sockets through WSL, which can still remove them. It needs
a WSL distribution besides `docker-desktop`.
Named volumes retain MySQL data and snapshots across ordinary restarts. Back up
both before any real upgrade. Removing volumes destroys their data.

The build pulls `python:3.12-slim` and `node:22-alpine` from Docker Hub. In a
terminal reached over SSH with key authentication, the pull fails with
`error getting credentials - err: exit status 1, out: A specified logon session
does not exist`. Docker Desktop keeps its credentials in Windows Credential
Manager, which a key-authenticated SSH logon cannot open. A terminal opened on
the laptop itself is not affected, and running the containers needs no pull.

Over SSH, either build once from a terminal on the laptop, or remove
`"credsStore": "desktop"` from `%USERPROFILE%\.docker\config.json` and give
`auths` one empty entry, `"https://index.docker.io/v1/": {}`. Docker then pulls
the public base images anonymously. Without an `auths` entry, Docker falls back
to the Windows credential helper and fails the same way. If Docker Desktop
writes `credsStore` back, remove it again.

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

There is no default password. If an account's password is lost, set a new one
(at least 12 characters). This also signs that account out everywhere:

```powershell
python -m app.cli reset-password --username EXISTING_USERNAME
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
The simulated vehicle crosses the middle of its own view, so the simulated
worker uses its own vertical approach line and ignores the line calibrated for
the camera.

## Real inference

Use `scripts/setup-worker.ps1` to create the isolated `.venv-worker`, install
the explicit GPU wheels and worker dependencies, download the vehicle and plate
weights that are missing from `models/`, and execute the same-process GPU check.
Downloading the vehicle detector needs `hf auth login` or `HF_TOKEN`, because its
repository is private. A successful install or compiled-CUDA flag alone is insufficient.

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
vehicle weights cannot substitute for it. The vehicle checkpoint must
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
so a vehicle at the end of the file is never joined to one at its start. With
`--play-once` the worker plays the file once and then exits, so a scored run is
exactly one play. A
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
  their expected plates and the access decisions the demo whitelist gives them
  (`crossing_order,expected_plate,expected_decision`); its content is in the
  [demo procedure](#demo-procedure).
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
| -------------- | -------------- | ------------------------------------- |
| 1              | B 1020 ZFN     | 0.9 s                                 |
| 2              | B 2082 TKE     | 4.4 s                                 |
| 3              | B 1134 RFW     | 14.4 s                                |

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

## Gate clip

Two phone recordings of a white car (plate B 1639 TAD) driving towards a
parking-gate post, kept in the ignored `data/gate/` folder:

- `data/gate/approach-1.mp4`: 1024×576, 30 fps, 175 frames (5.8 s).
- `data/gate/approach-2.mp4`: 1024×576, 30 fps, 283 frames (9.4 s).
- `data/gate/clip.mp4`: the two joined with 3 s of black frames between them,
  548 frames (18.3 s), re-encoded with OpenCV. Without the gap the second car
  appears inside the box of the first one, which has already crossed, and
  continues its track instead of starting its own.
- `data/gate/previous/`: the first pair of recordings of the same car, no
  longer used.

The camera is handheld, so the view drifts. The car moves down the frame as it
approaches; its box centre passes y ≈ 0.57 at about 3 s and 12.5 s of the joined
clip. Calibrate the approach line from (0.2, 0.57) to (0.9, 0.57), entered from
the negative side. Starting the line at x = 0.2 keeps out the boxes the vehicle
detector sometimes draws round the parking post on the left.

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-id CAM-01 --line 0.2 0.57 0.9 0.57 --direction negative_to_positive
```

Set `CCTV_SOURCE=data/gate/clip.mp4` in `apps/backend/.env`. One play gives
two passages with the confirmed plate B 1639 TAD. To run it, see
[Start and stop the worker](#start-and-stop-the-worker).

## Annotated view

The real worker can draw what it sees: the approach line with an arrow in the
entry direction, each tracked vehicle's box with its track number, class and
confidence (blue while approaching, green once crossed), and the plate box with
its latest reading (magenta, or red for an unreadable plate). `--show` opens a
window (press q or close it to stop the worker); `--record FILE` writes the
frames the worker processed to a video, at 5 fps since the worker processes
only a few frames a second.

The real worker also sends these frames to the API, at most five a second, and
the monitor page shows them above the recent passages. A passage's snapshot is
in its detail: click the passage there or in the access log. The API
keeps only each camera's latest frame, in memory, and stops serving it 3 s
after the worker stops sending, when the dashboard says the live view is
unavailable.

```powershell
cd apps/backend
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --play-once --show --record ..\..\data\gate\annotated.mp4
```

## Start and stop the worker

The real worker reads `CCTV_SOURCE` from `apps/backend/.env` (now
`data/gate/clip.mp4`, the [gate clip](#gate-clip)) and takes the approach line
from the camera configuration saved in the API, so the line needs no setting
again. It needs the containers running, because it sends its passages and live
frames to the API:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml up -d
```

Start it from `apps/backend` (these commands assume PowerShell is open at the
repository root):

```powershell
cd apps/backend
```

Run it continuously, replaying the clip like a camera that never stops. This is
what feeds the live view on the monitor page:

```powershell
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real
```

Or play the clip once and exit (two passages):

```powershell
..\..\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --play-once
```

Add `--show` to either command to also open the [annotated view](#annotated-view)
in a window.

Loading the models takes 20 to 30 s; the monitor page shows the worker as
"Menyiapkan model" until it is ready, then the live view appears. Every play
adds passages to the access log. Keep the monitor page open in a visible
browser tab while they come in: passage latency ends when the dashboard shows
the access decision (ADR 0001), so a decision that no visible dashboard showed
stays "Belum ditampilkan" in the access log, with no latency.

To stop the worker, press Ctrl+C in its terminal, or q in the `--show` window.
It reports itself stopped to the API. If its process is killed instead, the
monitor page shows the worker offline once its last heartbeat is 30 s old.

## Switch between the clip and the NVR

The worker can read either camera source: the gate clip (`CCTV_SOURCE`) or the
NVR's live stream (`NVR_SOURCE`). Configure both once in `apps/backend/.env`;
the NVR stream is an RTSP URL with the NVR's credentials, which stay in this
file only. For a Hikvision NVR, channel 1's main stream is:

```
NVR_SOURCE=rtsp://user:password@192.168.1.64:554/Streaming/Channels/101
```

(`102` is channel 1's sub-stream, `201` channel 2's main stream; a Dahua NVR uses
`rtsp://user:password@host:554/cam/realmonitor?channel=1&subtype=0`.) Escape
special characters in the password, such as `@` as `%40`. Check the URL first
with VLC (Media > Open Network Stream) from the worker's computer.

Restart the worker after changing `.env`. Choose the camera source with
`camera-source`; while the worker runs it follows within about 2 s, without
reloading its models:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source nvr
```

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source clip
```

The monitor page's live view shows the source it is reading ("Langsung · NVR"
or "Langsung · Klip video") with the approach line and detections drawn on it.
Choosing a source that is not configured in the worker's `.env` stops the live
view and the monitor page reports the camera as not configured. The choice is
saved, so the worker starts on the same source next time. `--play-once` always
plays the clip.

The NVR's view uses the clip's approach line until it has its own. Once the
live view shows where the line belongs, draw it for the NVR only:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-source nvr --line X1 Y1 X2 Y2 --direction negative_to_positive
```

The worker picks up the new line within 2 s. Passages from either source go to
the same access log; each passage's recognition context records its camera
source.

## Read the laptop's webcam

The worker can also read a webcam attached to its own computer, such as a
laptop's built-in camera, for trying recognition on a printed or on-screen
plate. Name the webcam by its device index in `apps/backend/.env`; the built-in
camera is `0`, a USB camera plugged in next to it usually `1`:

```
WEBCAM_SOURCE=0
```

First check that Windows sees the camera: the Camera app must show a picture,
and Settings > Privacy & security > Camera must allow camera access and
"Let desktop apps access your camera". If `Get-PnpDevice -Class Camera` lists
the camera with status `Unknown` instead of `OK`, it is switched off: many
laptops have a camera key (on ASUS often F10, or a key with a camera icon) or a
privacy shutter that disconnects it. Close the Camera app, Teams or any other
program using the camera before starting the worker; Windows gives the webcam
to one program at a time.

Restart the worker after changing `.env`, then choose the webcam:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source webcam
```

The live view then shows "Langsung · Webcam". The webcam uses the clip's
approach line until it has its own; hold a plate or a vehicle picture in front
of the camera, watch where it moves in the live view, and draw a line across
that path:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-source webcam --line 0.1 0.5 0.9 0.5 --direction negative_to_positive
```

`negative_to_positive` counts a vehicle moving down the picture across a
horizontal line, `positive_to_negative` one moving up. Plates are read only
inside a detected vehicle, and a passage is recorded only when that vehicle
crosses the line, so show the camera a whole vehicle (a toy car or a photo of
one) rather than a plate alone.
Switch back with `--camera-source clip` or `--camera-source nvr`.

## Open the real gate with the Arduino

The gate controller can open a model gate driven by an Arduino Uno (servo,
traffic light, HC-SR04 distance sensor, I2C LCD) instead of only printing
`SIMULATED opening`. The firmware is the PlatformIO project in `arduino-gate/`
(`src/main.cpp`). The original sketch, which opens on the distance sensor alone,
stays in the old project, `D:\Apps\PlatformIO\Projects\gate-access`.

1. Plug the Arduino in by USB and upload the ALPR firmware from the
   `arduino-gate` folder:

   ```powershell
   pio run -t upload
   ```

   The gate starts closed with the red light on, and the LCD shows
   "Waiting ALPR".

2. Find the Arduino's port in Device Manager under _Ports (COM & LPT)_ (for
   example "USB-SERIAL CH340 (COM3)"), or with
   `.\.venv\Scripts\python.exe -m serial.tools.list_ports`, and set it in
   `apps/backend/.env`:

   ```
   GATE_SERIAL_PORT=COM3
   ```

3. Close the PlatformIO serial monitor and the Arduino IDE: only one program
   can hold the port. Start the controller with the Arduino gate instead of
   `python -m app.worker.controller`:

   ```powershell
   .\.venv\Scripts\python.exe -m app.worker.controller --gate arduino
   ```

   It prints `Arduino gate ready on COM3`. Opening the port restarts the Uno,
   so the controller waits for the sketch's `READY` (about 2 s).

When the worker reads a whitelisted plate, the API issues a gate command; the
controller acknowledges it, sends `OPEN` to the Arduino and reports the command
executed once the Arduino answers `GATE OPEN`. The firmware turns the yellow
light on for 700 ms before moving the servo to 0° and changes to green after
500 ms of travel. If the gate does not open within 4 s, the command is reported
failed. If the Arduino is unplugged or does not answer `STATUS`, nothing is sent
and the controller tries again every second until the command expires (10 s).

The Arduino starts the closing sequence when a vehicle has come within 10 cm
and the sensor subsequently reads at least 15 cm or no echo. It also starts
closing after 1.5 s if no vehicle came and that same clearance condition holds.
Before closing, the firmware turns the yellow light on for 700 ms and reads
the sensor again. A valid reading below 15 cm cancels the closure and restores
green; a missing echo is treated as clear. The firmware moves the servo to 90°
and changes to red after 500 ms of travel.

Vehicles in a queue each get their own opening. Before every `OPEN` the
controller asks the Arduino for `STATUS`; while the gate is open for one vehicle,
the next accepted one's command waits and is sent once the gate has closed. The
wait does not let the command expire, unless the controller or the API stops. Keep a
gap of more than 15 cm on the model gate between vehicles: without it the gate
cannot tell two vehicles apart, the second passes on the first one's opening, and
the gate then opens once more for a vehicle that has already gone.

Every passage outcome also goes to the LCD, accepted or not: once a second the
controller reads `GET /api/v1/gate-decisions/latest` and, for a new outcome,
sends `SHOW <plate>|<decision>` before any `OPEN`. The LCD shows the plate on
the top row and `DITERIMA`, `DITOLAK` or `GAGAL BACA` (a recognition failure,
`Pelat ?` when no plate was read) below for 5 s, then the gate's status again.
The dashboard's monitor page shows the same outcome. An LCD that does not
answer never stops the gate from opening.

To check the Arduino without the API, open its serial monitor
(`pio device monitor -b 9600`), type `OPEN` and press Enter: it answers
`ACK OPEN` then `GATE OPEN`. `SHOW KT 1234 US|DITERIMA` answers `ACK SHOW`
and puts those two rows on the LCD.

Edit the firmware in VS Code through `alpr-ga.code-workspace` at the repository
root: it opens the repository only, and its settings give IntelliSense the
Arduino headers and the firmware's libraries. Build once (`pio run` in
`arduino-gate`) so the libraries are downloaded. Build and upload from a
terminal in `arduino-gate`; PlatformIO's toolbar buttons appear only when
`arduino-gate` itself is the opened folder.

## Demo procedure

This runs the whole system on the stand-in clip: the worker reads the clip with
the real models on the GPU, the API makes each access decision, the dashboard
shows each passage, the simulated gate opens for the accepted one, and the
system report scores the run. Run every command in PowerShell from the
repository root. Besides the first terminal, up to four more stay open during
the run: the API and the dashboard (option B only), the simulated gate and the
worker.

Before you start, check that you have:

- `.venv` with `apps/backend/requirements.txt` and `.venv-worker` from
  `scripts/setup-worker.ps1` ([Real inference](#real-inference));
- the model files `models/vehicle/best.pt`, `models/plate/best.pt`,
  `models/ocr/detection` and `models/ocr/recognition`
  ([model checkpoint register](MODEL_CHECKPOINTS.md));
- the clip `data/standin/clip.mp4` ([Stand-in clip](#stand-in-clip));
- `npm.cmd install --prefix apps/frontend` done once (option B only);
- the laptop on mains power. On battery the worker drops to about 3 frames a
  second and misses passages. `(Get-CimInstance Win32_Battery).BatteryStatus`
  prints 2 on mains power.

### 1. Start Docker Desktop and the containers

Start Docker Desktop and wait until it says the engine is running, then use
option A. If its build fails to pull images (see
[Containerized application](#containerized-application)), use option B.

**Option A: Compose.** Copy `docker/.env.example` to `docker/.env` and set two
different long URL-safe passwords in it. Then:

```powershell
docker compose --env-file docker/.env -f docker/docker-compose.yml up --build -d frontend
function alpr { docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m @args }
```

The dashboard is at `http://localhost:5173` and the API at
`http://127.0.0.1:8000`. The `alpr` function runs the backend's command-line
tools inside the API container; define it again in each new terminal that uses
it.

**Option B: MySQL in a container, API and dashboard on Windows.** Choose a
database password, start MySQL from the local `mysql:8.4` image, and create the
schema:

```powershell
$password = "CHOOSE-A-LONG-URL-SAFE-PASSWORD"
docker run -d --name alpr-mysql -p 127.0.0.1:3306:3306 -v alpr-mysql-data:/var/lib/mysql -e MYSQL_ROOT_PASSWORD=$password -e MYSQL_DATABASE=alpr -e MYSQL_USER=alpr -e MYSQL_PASSWORD=$password mysql:8.4
```

Copy `apps/backend/.env.example` to `apps/backend/.env` and set
`DATABASE_URL=mysql+pymysql://alpr:CHOOSE-A-LONG-URL-SAFE-PASSWORD@127.0.0.1:3306/alpr`
with the same password. When `docker logs alpr-mysql` shows `ready for
connections` on port 3306 (about 20 s), run:

```powershell
$env:PYTHONPATH = "apps/backend"
function alpr { .\.venv\Scripts\python.exe -m @args }
alpr alembic -c apps/backend/alembic.ini upgrade head
```

In a second terminal, start the API, and in a third, the dashboard:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/backend --host 127.0.0.1 --port 8000
```

```powershell
npm.cmd --prefix apps/frontend run dev
```

The dashboard is at `http://localhost:5173` once Vite prints its address.
Snapshots are stored in `data/snapshots`.

### 2. Create the admin account and the device credentials

With option A, copy `apps/backend/.env.example` to `apps/backend/.env` now;
with option B you already did. Then, in the first terminal:

```powershell
alpr app.cli bootstrap --username admin
alpr app.cli device --device-id worker-01 --kind inference_worker
alpr app.cli device --device-id controller-01 --kind gate_controller
```

`bootstrap` asks for the Admin's password (at least 12 characters). Each
`device` command prints a key once: put the worker's key in
`apps/backend/.env` as `WORKER_API_KEY` and the gate controller's as
`CONTROLLER_API_KEY`. Running `device` again replaces a lost key.

Keep `CCTV_SOURCE=data/standin/clip.mp4` and `MODEL_VERSION` as `.env.example`
has them.

### 3. Set up the whitelist

Open `http://localhost:5173`, sign in as `admin`, open **Whitelist
Kendaraan** and add two whitelist entries with **Tambah Kendaraan**:

| Nomor Pelat | Nama Pemilik | Status aktif |
| ----------- | ------------ | ------------ |
| B 1020 ZFN  | any name     | on           |
| B 1134 RFW  | any name     | off          |

Do not add B 2082 TKE. The clip's three passages then cover the three access
decision reasons, and `data/standin/ground-truth.csv` must hold the decisions
they should get:

```csv
crossing_order,expected_plate,expected_decision,whitelist
1,B 1020 ZFN,Diterima,active entry
2,B 2082 TKE,Ditolak,not registered
3,B 1134 RFW,Ditolak,inactive entry
```

The `whitelist` column is a note; the report ignores it.

### 4. Calibrate the approach line

```powershell
alpr app.cli camera-config --camera-id CAM-01 --line 0.1 0.65 0.85 0.65 --direction negative_to_positive
```

This is the clip's approach line: a horizontal line across the road at 65% of
the frame height, which vehicles approaching the camera cross from the negative
to the positive side ([Stand-in clip](#stand-in-clip) says why it stops short of
the right edge). The worker reads it when it starts.

### 5. Start the simulated gate

In a new terminal:

```powershell
$env:PYTHONPATH = "apps/backend"
.\.venv\Scripts\python.exe -m app.worker.controller
```

It prints nothing until it receives a gate command.

### 6. Watch the dashboard

In the browser, open **Monitor** and leave it in front for the
whole run. The page lists the five newest passages and reports each access decision as displayed when it shows it,
and passage latency ends at that moment ([ADR 0001](adr/0001-passage-latency-starts-at-line-crossing.md)).
The monitor stops polling while its tab is hidden, so a passage decided then is
displayed late and fails the 2,000 ms limit.

### 7. Run the worker on one play of the clip

In a new terminal:

```powershell
$env:PYTHONPATH = "apps/backend"
$from = Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"
.\.venv-worker\Scripts\python.exe -m app.worker.run --adapter real --play-once
$to = Get-Date -Format "yyyy-MM-ddTHH:mm:ssK"
```

The worker loads and warms up the three models (about 45 s on this laptop,
with Paddle warnings about cuDNN and ccache that do not matter), plays the clip
once in real time (14.7 s) and exits. `--play-once` stops it before the clip
starts again, so the run is exactly one play. While it runs, the monitor shows:

1. B 1020 ZFN, **Diterima**, owner shown. The simulated gate terminal prints
   `SIMULATED opening for passage N: gate command ID`.
2. About 3.5 s later, B 2082 TKE, **Ditolak**, _Pelat tidak terdaftar di
   whitelist_.
3. About 10 s after that, B 1134 RFW, **Ditolak**, _Pelat terdaftar tetapi
   status nonaktif_.

No gate command is issued for the two Ditolak passages.

### 8. Run the system report

In the worker's terminal, which holds `$from` and `$to`:

```powershell
alpr app.evaluation system data/standin/ground-truth.csv --from $from --to $to
```

With option A the file must be inside the container: first run
`docker compose --env-file docker/.env -f docker/docker-compose.yml cp data/standin/ground-truth.csv backend:/tmp/ground-truth.csv`,
then name `/tmp/ground-truth.csv` in the command. The times carry their UTC
offset, so they mean the same inside the container.

The report scores the passages that crossed the approach line between `$from`
and `$to`, pairs them with the ground-truth rows in crossing order and ends with
`Keseluruhan ... LULUS` when the run has three passages, decision accuracy is at
least 90%, CER at most 10% and every passage was displayed within 2,000 ms.
[Research evaluation](RESEARCH_EVALUATION.md#system-report) explains every line.
If the count is wrong, check the power and that the line was calibrated before
the worker started; if a latency is missing, the monitor was not in front.

On 2026-11-19 this procedure ran on this laptop and passed with both options:
three passages, decision accuracy 100% and CER 0% each time. Passage latency was
334, 856 and 591 ms with option B, and 523, 660 and 626 ms with option A.
On 2026-11-29, after the move of training into this repository and migration
`0003`, it passed again with option A: three passages, decision accuracy 100%,
CER 0% and passage latency 389, 490 and 709 ms. A monitor window that is
minimised or fully covered counts as hidden, so keep it visible beside the
worker's terminal.

### 9. Trace a passage

For one passage, open **Log Akses** and click its row: the detail shows the
snapshot the worker sent, the confirmed plate, the access decision and the
passage latency. The simulated gate terminal shows the gate command line for
the accepted passage. Its record and gate command can be read from the
database; with option B:

```powershell
docker exec alpr-mysql mysql -ualpr -p -e "SELECT * FROM passages\G SELECT * FROM gate_commands\G" alpr
```

### 10. Show a recognition failure, unscored

After the report, publish a passage whose plate the worker could not read, from
the simulated worker:

```powershell
.\.venv\Scripts\python.exe -m app.worker.run --adapter simulated --failure PLATE_UNREADABLE --once
```

The monitor shows it as _Perlu verifikasi manual_, with no access decision and
no gate command. It crossed after `$to`, so running the report of step 8 again
prints the same result: the recognition failure is not scored.

### 11. Stop

Press Ctrl+C in the simulated gate, API and dashboard terminals. Then stop the
containers: `docker compose --env-file docker/.env -f docker/docker-compose.yml stop`
(option A) or `docker stop alpr-mysql` (option B). Their data stays in the named
volumes for the next run.

## Simulated gate semantics

The controller polls short-lived commands, acknowledges them, and marks them executed. Each simulated opening lasts 5 s, and the next accepted passage's command waits for it to end, as with the real gate. It prints `SIMULATED opening`; it does not connect to physical hardware unless started with `--gate arduino` (see [Open the real gate with the Arduino](#open-the-real-gate-with-the-arduino)). Replayed or historical decisions never create commands.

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

---

Webcam:

`docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source webcam`

NVR:

`docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source nvr`

Test clip:

`docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-source --camera-source clip`

The camera points at a different scene in each case, so set a line once for each:

`docker compose --env-file docker/.env -f docker/docker-compose.yml exec backend python -m app.cli camera-config --camera-source webcam --line 0.1 0.5 0.9 0.5 --direction negative_to_positive`

Things to know for each input:

Webcam: the camera must be on, and the Camera app, Teams or similar must be closed, because Windows gives the webcam to one program at a time.
NVR: this laptop must be on the same network as 10.20.136.249. If the live view goes dark after switching, check the stream in VLC (Media → Open Network Stream) first.
Clip: it loops forever like a camera. To score it once (one play, then stop), start the worker with --play-once; that always plays the clip, whatever input you've chosen.

You only need to restart the worker after editing .env, for example a new NVR address or a different webcam number. Press Ctrl+C in the ALPR worker tab, then press ↑ and Enter.

For officers and admins using the running system, see the short user guide in Indonesian: docs/USER_GUIDE.md.
