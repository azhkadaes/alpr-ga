# Gerbang OIKN ALPR

This monorepo implements a one-lane ALPR gate prototype for Windows:

```text
CCTV/RTSP -> Python inference worker -> FastAPI -> MySQL
                                         |  |
                                         |  +-> simulated gate controller
                                         +----> React/Vite dashboard
```

FastAPI is the authority for whitelist lookup, access decisions, persistence,
and gate authorization. The browser renders server results
and never calls a model or calculates an access decision. MySQL is the only
application database in development, tests, and deployment.

## Repository layout

- `apps/backend/app`: FastAPI API, SQLAlchemy models, access decision, worker,
  simulated controller, CLI, and evaluation utilities
- `apps/backend/migrations`: versioned Alembic migrations
- `apps/backend/app/tests`: unit and MySQL integration tests
- `apps/frontend`: React, TanStack Router, and Vite dashboard
- `training`: dataset download and preparation, YOLO11m vehicle detector
  training and detection metrics
- `arduino-gate`: firmware for the Arduino gate (servo and LCD)
- `docs/WINDOWS_RUNBOOK.md`: complete Windows setup and operating commands
- `docs/RESEARCH_EVALUATION.md`: detection, OCR, decision, and latency evaluation
- `docs/CODING_STANDARDS.md`: the rules every change is reviewed against
- `docker/docker-compose.yml`: MySQL, migration, API, and frontend services

## Implemented behavior

- Exact decision order: a confirmed plate read below the frozen OCR confidence
  threshold (`OCR_CONFIDENCE_THRESHOLD`) is a recognition failure
  (`LOW_CONFIDENCE`) with no access decision; otherwise the whitelist decides
  `PLATE_NOT_REGISTERED`, `ENTRY_DISABLED` (both *Ditolak*) or
  `WHITELIST_MATCH` (*Diterima*)
- One stored passage per vehicle, holding its crossing time, snapshot,
  confirmed plate, access decision or recognition failure, and display time
- Idempotent worker publishing and controller acknowledgement
- Local accounts with separate Admin and Security Officer permissions, created
  and changed with `python -m app.cli`
- Separate hashed credentials for workers and gate controllers, issued with
  `python -m app.cli device`
- Authenticated snapshots, failure alerts, heartbeats, device health and REST
  polling
- An access log of passages with their access decision or recognition failure,
  filtered on the server by crossing date, access decision and plate or owner;
  recognition failures are marked as needing manual verification
- Simulated inference adapter until trained weights are supplied
- Real YOLOv11/PaddleOCR adapter that requires local weights and NVIDIA support
- Vehicle-local tracking and one passage per directional approach-line
  crossing, with at least two matching distinct-frame readings and selected evidence
- Independent visible-page monitor polling at 500 ms, secondary data at 5 s,
  and whitelist at 30 s; the five newest passages are listed, each with its own
  access decision and gate state

## Roles and permissions

| Operation | Admin | Security Officer |
| --- | --- | --- |
| Monitor the recent passages, recognition failures and device health | Yes | Yes |
| View the access log, snapshots and gate commands | Yes | Yes |
| Read the whitelist | Yes | Yes |
| Add, edit, deactivate, delete or restore whitelist entries | Yes | No |
| Manage accounts, roles or device keys | No | No |
| Publish passages or acknowledge gate commands | No | No |

The API enforces these rules on every request, not only in the dashboard; the
dashboard also hides whitelist changes from Security Officers. Accounts, roles
and device keys are managed only from the command line with `python -m app.cli`:
`bootstrap` creates an Admin unless given `--role security_officer`, `set-role`
revokes the account's sessions and refuses to demote the last active Admin, and
`device` issues a new key that replaces the old one. Only the worker's device
key can publish passages, and only the gate controller's can acknowledge gate
commands.

## How the worker talks to the API

The API documents every endpoint itself: start it and open
`http://127.0.0.1:8000/docs`. The worker sends its device key in the
`X-Device-Key` header on every request and makes three calls per vehicle that
crosses the approach line:

1. **Start a passage**: `POST /api/v1/passages` with the worker's client
   passage id, the camera and the time of the frame in which the vehicle crossed
   the line. The response carries the passage id used by the next two calls.
2. **Upload its snapshot**: `POST /api/v1/passages/{passage_id}/snapshot` with
   the JPEG as the request body.
3. **Close it**, with either the confirmed plate,
   `POST /api/v1/passages/{passage_id}/confirmed-plate`, or a recognition
   failure, `POST /api/v1/passages/{passage_id}/recognition-failure`. Both carry
   the recognition context (track, vehicle class and plate readings). For a
   confirmed plate the API makes the access decision and, for *Diterima*, issues
   a gate command. A confirmed plate read below the OCR confidence threshold
   gets no access decision: the passage becomes a recognition failure (status
   `failed`, failure type `LOW_CONFIDENCE`) that keeps the plate and its
   confidence for the security officer.

Publishing is idempotent per client passage id: the worker retries a call that
failed in transit, and repeating a call with the same values returns the same
response without creating a second passage. A repeat with different values is
rejected with `409 IDEMPOTENCY_CONFLICT`. A passage that is not closed within
`PASSAGE_TIMEOUT_SECONDS` (5 s) becomes a recognition failure (status `expired`,
failure type `TIMED_OUT`), and later calls for it are rejected with
`409 PASSAGE_CLOSED`.

Before publishing, the worker reads its camera and approach line from
`GET /api/v1/worker/config`. Every `WORKER_HEARTBEAT_INTERVAL_SECONDS` it sends
`POST /api/v1/devices/{device_id}/heartbeat` with its runtime state, which the
dashboard shows as device health; after `WORKER_STALE_AFTER_SECONDS` without a
heartbeat the worker shows as disconnected. The simulated gate controller sends
the same heartbeat, polls `GET /api/v1/gate-commands/pending` for gate commands
(each references its passage), reports a command as waiting while the gate is
still open for an earlier passage, and acknowledges it, then reports it executed, through `POST /api/v1/gate-commands/{command_id}/ack`. It also reads
`GET /api/v1/gate-decisions/latest`, the gate's latest passage outcome, for the
gate's LCD.

## Start on Windows

Follow [the Windows runbook](docs/WINDOWS_RUNBOOK.md). Once it is running, officers and admins use the short user guide in Indonesian, [docs/USER_GUIDE.md](docs/USER_GUIDE.md). The required order is:

1. Configure `docker/.env` from its example, then start the MySQL/API/frontend
   containers using the runbook. Migrations run before API startup.
2. Bootstrap the initial account and provision worker/controller keys securely.
3. Configure the native Windows worker using `apps/backend/.env.example`.
4. Calibrate the virtual line; install both GPU engines and approved model files
   for real inference, or run the simulated worker without a GPU.
5. Start the native worker and the simulated gate controller.

The API refuses to start when the database is not at the current Alembic head.
There is no automatic schema creation or SQLite fallback.

Schema changes are new Alembic revisions in `apps/backend/migrations/versions`;
`alembic upgrade head` (the Compose `migrate` service) applies them.

## Train, deploy and evaluate

The three workflows run independently. Data and weights live on Hugging Face,
not in Git; the private repositories need `hf auth login` or `HF_TOKEN`.

**Train** the vehicle detector on a separate CUDA machine, not the gate laptop
while the worker runs. Install the CUDA build of torch, then:

```powershell
python -m pip install -r training/requirements.txt
python training/get_dataset.py
python training/train.py --device 0
```

`get_dataset.py` downloads the prepared splits of `azhkadaes/alpr-oikn` at a
pinned commit into `data/dataset_archive` and checks their sizes;
`get_dataset.py --raw` downloads the raw images, which
`training/prepare_dataset.py` turns into a prepared dataset. `train.py` runs
the recipe of the deployed checkpoint as one 104-epoch run and writes
`runs/<name>/weights/best.pt`.

**Deploy**: `scripts/setup-worker.ps1` downloads the vehicle detector
(`azhkadaes/alpr-oikn-vehicle`) and the plate detector at pinned revisions into
`models/`, keeping files already there. A new checkpoint is promoted as the
[model checkpoint register](docs/MODEL_CHECKPOINTS.md#promoting-a-new-checkpoint)
describes.

**Evaluate** detection with `training/evaluate.py` and the running system with
`python -m app.evaluation`; see [research evaluation](docs/RESEARCH_EVALUATION.md).

## Verification

Backend tests require a disposable MySQL database whose name ends in `_test`:

```powershell
$env:ALPR_TEST_DATABASE_URL = "mysql+pymysql://test-user:test-password@127.0.0.1:3306/alpr_test"
cd apps/backend
..\..\.venv\Scripts\python.exe -m pytest -q

cd ..\frontend
npm.cmd run typecheck
npm.cmd test
npm.cmd run lint
npm.cmd run build
```

A physical boom gate, architecture modification and multi-camera scaling are
outside this prototype.

Each model's source, pinned revision, SHA-256 and qualification status is in
[the model checkpoint register](docs/MODEL_CHECKPOINTS.md); the tested GPU
runtime is in [the Windows runbook](docs/WINDOWS_RUNBOOK.md#real-inference).
