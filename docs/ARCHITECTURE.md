# System architecture

How Gerbang OIKN ALPR works, end to end: from a camera frame, through the
models, to the API's access decision and the gate opening. Every section points
at the code that implements it.

Paths are relative to the repository root. `app/` means `apps/backend/app/`.

---

## 1. The big picture

Five processes cooperate. Only one of them, the **FastAPI backend**, makes
decisions or writes to the database. Everything else is a client of it.

```mermaid
flowchart LR
    CAM["CCTV / clip / webcam"] -->|frames| W
    subgraph PC["Gate laptop (native Windows)"]
        W["Inference worker<br/>python -m app.worker.run"]
        C["Gate controller<br/>python -m app.worker.controller"]
    end
    subgraph DOCKER["Docker Compose"]
        API["FastAPI backend<br/>app/main.py"]
        DB[("MySQL 8.4")]
        FE["Dashboard<br/>React + TanStack Start"]
    end
    W -- "HTTP + X-Device-Key<br/>passages, snapshot, heartbeat, live frame" --> API
    C -- "HTTP + X-Device-Key<br/>poll pending, ack, latest decision" --> API
    API <--> DB
    FE -- "HTTP + session cookie<br/>(proxied /api/*)" --> API
    C -- "USB serial 9600 baud<br/>OPEN / SHOW" --> ARD["Arduino gate<br/>servo, LCD, HC-SR04"]
```

| Process | Started by | Code | Talks to |
| --- | --- | --- | --- |
| Inference worker | `python -m app.worker.run --adapter real` | `app/worker/run.py` | Camera, API |
| FastAPI backend | Compose `backend` service (`uvicorn app.main:app`) | `app/main.py` | MySQL |
| MySQL | Compose `database` service | `docker/docker-compose.yml` | — |
| Dashboard | Compose `frontend` service | `apps/frontend/src` | API (via its own `/api` proxy) |
| Gate controller | `python -m app.worker.controller [--gate arduino]` | `app/worker/controller.py` | API, Arduino |
| Arduino firmware | PlatformIO upload | `arduino-gate/src/main.cpp` | Controller (serial) |

Two design rules hold the whole thing together:

1. **The API is the only authority.** The worker never looks at the whitelist;
   the browser never decides anything; the controller never opens the gate
   without a gate command the API issued. ([README](../README.md))
2. **Nobody pushes.** There are no websockets or callbacks. The worker *pushes
   data in* with HTTP POSTs; the dashboard and the controller *pull* with
   polling. That makes every client restartable and every request retryable.

---

## 2. Layers inside the backend

```text
app/main.py                      ← FastAPI app, error handlers, startup check, 1 s maintenance loop
app/api/v1/routes/*.py           ← HTTP layer: parse, authenticate, call a service, commit
app/core/auth.py                 ← who is calling: user session cookie or device key, rate limits
app/schemas/requests.py          ← Pydantic request bodies (strict: extra fields rejected)
app/services/*.py                ← business rules: passage protocol, access decision, dashboard views
app/db/models.py, session.py     ← SQLAlchemy tables, MySQL engine
apps/backend/migrations/         ← Alembic; the API refuses to start if the DB is not at head
```

| Layer | File | What lives there |
| --- | --- | --- |
| Entry | [app/main.py](../apps/backend/app/main.py) | `lifespan()` checks the Alembic head, starts `monitor()` that runs `maintenance.tick()` every second; JSON error envelope `{"error": {code, message, field}}` |
| Routes | [routes/passages.py](../apps/backend/app/api/v1/routes/passages.py) | The worker's 4 publishing endpoints |
| | [routes/runtime.py](../apps/backend/app/api/v1/routes/runtime.py) | Worker config, live frame, heartbeat, monitor, snapshots, gate commands, controller ack |
| | [routes/access_log.py](../apps/backend/app/api/v1/routes/access_log.py) | `GET /passages` (access log), `/passages/{id}`, `/stats/daily` |
| | [routes/whitelist.py](../apps/backend/app/api/v1/routes/whitelist.py) | Whitelist CRUD (writes need `admin_user`) |
| | [routes/accounts.py](../apps/backend/app/api/v1/routes/accounts.py) | Login / me / logout |
| Auth | [core/auth.py](../apps/backend/app/core/auth.py) | `current_user`, `admin_user`, `device_auth`, `inference_worker`, `worker`, `controller`, `limit()` |
| Services | [services/passages.py](../apps/backend/app/services/passages.py) | `start_passage`, `record_confirmed_plate`, `record_recognition_failure`, `expire_pending` |
| | [services/access_decision.py](../apps/backend/app/services/access_decision.py) | `normalize_plate`, `plate_key`, `is_valid_plate`, `decide_access` |
| | [services/dashboard.py](../apps/backend/app/services/dashboard.py) | `monitor_view`, `passage_view`, `device_health` |
| Data | [db/models.py](../apps/backend/app/db/models.py) | `User`, `Session`, `Camera`, `Device`, `Whitelist`, `Snapshot`, `Passage`, `GateCommand` |
| Config | [core/config.py](../apps/backend/app/core/config.py) | `OCR_CONFIDENCE_THRESHOLD=0.70`, `PASSAGE_TIMEOUT_SECONDS=5`, `GATE_COMMAND_TTL_SECONDS=10`, plate regex |

### Authentication: two kinds of caller

| Caller | Credential | Checked by | Can do |
| --- | --- | --- | --- |
| Browser (Admin / Security Officer) | `alpr_session` cookie → SHA-256 → `sessions` row | `current_user` (+ `origin_check` for writes) | Read everything; Admin also edits the whitelist |
| Inference worker | `X-Device-Key` header → SHA-256 → `devices.key_hash`, `kind = inference_worker` | `device_auth` → `inference_worker` → `worker` | Publish passages (≤300/min), live frames, read config |
| Gate controller | `X-Device-Key`, `kind = gate_controller` | `device_auth` → `controller` | Poll and acknowledge gate commands (≤300/min) |

These are FastAPI dependencies, so the route signature tells you who may call
it: `device=Depends(worker)` means "worker key only".

---

## 3. The worker: from pixels to a confirmed plate

Everything here runs on the gate laptop, outside Docker, because it needs the
NVIDIA GPU.

```mermaid
flowchart TB
    subgraph T1["Thread: capture (app/worker/capture.py)"]
        SRC["open_source(): FFmpeg / DirectShow"] --> LF["LatestFrame: one-slot buffer<br/>(old frames overwritten)"]
    end
    subgraph MAIN["Main loop (app/worker/run.py main)"]
        TAKE["capture.take()<br/>drop frames > 1 s old"] --> CT["CameraTracking.process()<br/>sample every 0.1 s"]
        CT --> DV["adapter.detect_vehicles()<br/>YOLO11m: mobil/motor/truk/bis"]
        DV --> VF["VehicleFlow.process_frame()<br/>IoU tracking + line crossing"]
        VF -->|tracks due a reading, every 0.2 s| RP["adapter.read_plates()<br/>YOLO plate det → PaddleOCR"]
        RP --> SPT["select_plate_text()<br/>regex + 8→B fixes"]
        SPT --> VF
        VF -->|crossing| CC["choose_candidate()<br/>2 agreeing frames in last 1.5 s"]
        CC --> PP["publish_passage()"]
    end
    LF --> TAKE
    subgraph T2["Background threads"]
        HB["heartbeat() every 10 s"]
        CW["ConfigWatch: GET worker/config every 2 s"]
        LFS["LiveFrameSender: PUT live-frame ≤5 fps"]
    end
    VF -. annotate() .-> LFS
```

### Step by step

| # | What happens | Code |
| --- | --- | --- |
| 1 | A background thread reads the source and keeps **only the newest frame** (no queue, so inference never lags behind real time). Video files are paced at their own FPS and loop. | `LatestFrame` in [capture.py:29](../apps/backend/app/worker/capture.py#L29) |
| 2 | The main loop takes that frame, skips it if older than 1 s, and samples at most every `FRAME_SAMPLE_INTERVAL_SECONDS` (0.1 s). | `main()` loop in [run.py:251](../apps/backend/app/worker/run.py#L251), `CameraTracking.process` [run.py:41](../apps/backend/app/worker/run.py#L41) |
| 3 | **Model 1 – vehicle detector.** YOLO11m (trained by `training/train.py`) finds `mobil`, `motor`, `truk`, `bis` with class-agnostic NMS so one vehicle is one box. | `YoloPaddleAdapter.detect_vehicles` [adapters.py:158](../apps/backend/app/worker/adapters.py#L158) |
| 4 | **Tracking.** Boxes are matched to existing tracks by IoU ≥ 0.3. Each track has a `client_passage_id` (UUID) generated once — this becomes the idempotency key on the API. | `VehicleFlow._assign` [vehicle_flow.py:110](../apps/backend/app/worker/vehicle_flow.py#L110) |
| 5 | **Model 2 – plate detector.** For tracks not read in the last 0.2 s, each vehicle crop goes through the YOLO plate model in one batched call. | `read_plates` [adapters.py:170](../apps/backend/app/worker/adapters.py#L170) |
| 6 | **Model 3 – OCR.** The best plate crop goes to PaddleOCR (PP-OCRv5). The text tokens are combined into a plate that matches `^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$`, fixing region-letter look-alikes (`8`→`B`). Sharpness (Laplacian variance) and crop size are recorded. | `read_plate` [adapters.py:183](../apps/backend/app/worker/adapters.py#L183), `select_plate_text` [ocr_text.py:28](../apps/backend/app/worker/ocr_text.py#L28) |
| 7 | **Line crossing.** The vehicle centre's signed distance from the approach line is computed each frame; a sign flip in the configured direction (and inside the segment) is a crossing. The frame time is `crossed_at`, where passage latency starts ([ADR 0001](adr/0001-passage-latency-starts-at-line-crossing.md)). | `VehicleFlow._side` / `process_frame` [vehicle_flow.py:100](../apps/backend/app/worker/vehicle_flow.py#L100), [:154](../apps/backend/app/worker/vehicle_flow.py#L154) |
| 8 | **Confirmation.** Of the readings from the last 1.5 s, the usable ones (valid format, ≥24×8 px, sharp, not clipped, distinct frames) vote. The plate needs **≥2 agreeing readings** and no tie; the winner is the most confident among the sharp ones. Otherwise an `unconfirmed_reason` is recorded. | `choose_candidate` [burst.py:50](../apps/backend/app/worker/burst.py#L50) |
| 9 | The crossing becomes a `FinalizedVehicle` and is published. | `publish_passage` [run.py:98](../apps/backend/app/worker/run.py#L98) |

The simulated mode (`--adapter simulated`) swaps steps 1–6 for
`SimulatedCamera` and `SimulatedAdapter` ([adapters.py:29](../apps/backend/app/worker/adapters.py#L29)):
a fake truck with a fixed plate crosses the middle every 4 s. No GPU needed;
the rest of the pipeline is identical.

---

## 4. The passage protocol: worker → API

One vehicle = one **passage** = three HTTP calls. All go through `Publisher`
([publisher.py](../apps/backend/app/worker/publisher.py)), which sets
`X-Device-Key`, uses a 3 s timeout, and retries 5xx / 429 / network errors up
to 4 times with backoff (0.25 → 0.5 → 1 s).

```mermaid
sequenceDiagram
    autonumber
    participant W as Worker<br/>run.py publish_passage
    participant A as API routes/passages.py
    participant S as services/passages.py
    participant D as MySQL
    W->>A: POST /passages {client_passage_id, camera_id, crossed_at}
    A->>S: start_passage()
    S->>D: lock device row, find or INSERT passage (status=processing)
    A-->>W: 201 {passage_id, status:"processing"}
    W->>A: POST /passages/{id}/snapshot (raw JPEG body)
    A->>A: ≤5 MiB, re-encode with Pillow
    A->>D: INSERT snapshots, passage.snapshot_id
    A-->>W: 201 {snapshot_id, snapshot_url}
    alt plate confirmed
        W->>A: POST /passages/{id}/confirmed-plate {plate, confidence_ocr, ..., recognition_context}
        A->>S: record_confirmed_plate()
        S->>S: confidence_ocr < 0.70 ? → failed/LOW_CONFIDENCE
        S->>D: SELECT whitelist WHERE plate_key=… FOR UPDATE
        S->>S: decide_access(entry) → Diterima / Ditolak
        S->>D: UPDATE passage status=decided
        opt Diterima and decided within 10 s of crossing
            S->>D: INSERT gate_commands (status=issued, expires_at=now+10 s)
        end
        A-->>W: {decision, reason, gate_command_issued}
    else no plate / unreadable / unconfirmed
        W->>A: POST /passages/{id}/recognition-failure {failure_type, recognition_context}
        A->>S: record_recognition_failure()
        S->>D: UPDATE passage status=failed
    end
```

### Request bodies (from `app/schemas/requests.py`)

```jsonc
// 1. POST /api/v1/passages                         → PassageStart
{ "client_passage_id": "6f1c…-uuid", "camera_id": "CAM-01",
  "crossed_at": "2026-12-10T03:14:15.123+00:00" }

// 2. POST /api/v1/passages/{id}/snapshot            → raw image/jpeg body

// 3a. POST /api/v1/passages/{id}/confirmed-plate    → ConfirmedPlate
{ "plate": "KT 1234 US", "raw_ocr_text": "KT 1234 US | 09.28",
  "confidence_ocr": 0.93, "confidence_detection": 0.88,
  "model_version": "yolo11m_dataset_archive-8+ppocrv5",
  "recognition_context": {
    "track_id": "7", "vehicle_class": "mobil", "source": "real", "camera_source": "clip",
    "selected_frame_id": "2026-12-10T03:14:14.9+00:00",
    "readings": [ { "frame_id": "…", "timestamp": "…", "plate": "KT 1234 US",
                    "confidence_ocr": 0.93, "confidence_detection": 0.88 } ],
    "unconfirmed_reason": null } }

// 3b. POST /api/v1/passages/{id}/recognition-failure → RecognitionFailure
{ "failure_type": "PLATE_UNREADABLE", "recognition_context": { … "unconfirmed_reason": "insufficient_confirmation" } }
```

### The access decision

[`record_confirmed_plate`](../apps/backend/app/services/passages.py#L55) and
[`decide_access`](../apps/backend/app/services/access_decision.py#L26), in order:

```text
confidence_ocr < OCR_CONFIDENCE_THRESHOLD (0.70)  → status=failed,  failure_type=LOW_CONFIDENCE   (no decision)
no whitelist row with this plate_key              → Ditolak,  PLATE_NOT_REGISTERED
row exists but status = false                     → Ditolak,  ENTRY_DISABLED
row exists and active                             → Diterima, WHITELIST_MATCH  → GateCommand issued
```

`plate_key` is the plate uppercased with spaces removed (`"KT 1234 US"` →
`"KT1234US"`), and the same function is used by the worker, the whitelist and
the decision, so formatting never causes a mismatch.

### Safety properties built into the protocol

| Property | How | Where |
| --- | --- | --- |
| Retries never duplicate | `UNIQUE(device_id, client_passage_id)`; same values → same response; different → `409 IDEMPOTENCY_CONFLICT` | `start_passage`, `record_confirmed_plate` |
| Concurrent retries serialised | `SELECT … FOR UPDATE` on the device row | `lock_device` [passages.py:22](../apps/backend/app/services/passages.py#L22) |
| Stuck passages still reach the officer | After 5 s in `processing` → `expired` / `TIMED_OUT` | `expire_pending` [passages.py:114](../apps/backend/app/services/passages.py#L114), run every 1 s from `main.py` |
| A stale decision cannot open the gate for the next car | Command only if decided ≤10 s after crossing; command expires 10 s after issue | [passages.py:87-91](../apps/backend/app/services/passages.py#L87) |
| Device impersonation | Worker key cannot ack commands; controller key cannot publish | `worker` / `controller` dependencies |

---

## 5. The gate command: API → controller → (simulated or Arduino) gate

The controller is a 1-second polling loop. It never decides anything; it only
executes `GateCommand` rows the API created.

```mermaid
sequenceDiagram
    autonumber
    participant C as Controller<br/>controller.py cycle()
    participant A as API routes/runtime.py
    participant D as MySQL
    participant G as Arduino<br/>main.cpp
    loop every 1 s
        C->>A: POST /devices/controller-01/heartbeat
        C->>A: GET /gate-decisions/latest
        A-->>C: {passage_id, plate, decision, failure_type}
        alt new passage_id
            C->>G: SHOW KT 1234 US|DITERIMA
            G-->>C: ACK SHOW
        end
        C->>A: GET /gate-commands/pending
        A->>D: issued → delivered, controller_id = me (FOR UPDATE)
        A-->>C: [{id, passage_id, status:"delivered", expires_at}]
        C->>A: POST /gate-commands/{id}/ack {status:"acknowledged"}
        alt --gate simulated (default)
            C->>A: POST …/ack {status:"executed", "SIMULATED gate opening"}
        else --gate arduino
            C->>G: OPEN
            G-->>C: ACK OPEN … GATE OPEN
            C->>A: POST …/ack {status:"executed"} (or "failed" on timeout)
        end
    end
    Note over G: servo to 0°, green light;<br/>HC-SR04 closes it once the car passed
```

### Gate command state machine

```mermaid
stateDiagram-v2
    [*] --> issued: record_confirmed_plate (Diterima)
    issued --> delivered: GET /gate-commands/pending
    delivered --> acknowledged: ack {acknowledged}
    delivered --> failed: ack {failed}
    acknowledged --> executed: ack {executed}
    acknowledged --> failed: ack {failed}
    issued --> expired: expire_pending (expires_at passed)
    delivered --> expired
    acknowledged --> expired
```

Transitions are enforced in `acknowledge()`
([runtime.py:144](../apps/backend/app/api/v1/routes/runtime.py#L144)). The
controller acknowledges *before* moving the servo, so a command the API already
expired is refused (`409 COMMAND_CLOSED`) and the gate stays shut — it fails
closed.

### What "simulated gate access" means

`python -m app.worker.controller` without `--gate` runs `cycle(client, id, gate=None)`.
It walks the same HTTP state machine (`acknowledged` → `executed`) but replaces
the serial I/O with `print("SIMULATED opening …")`. The API, database and
dashboard cannot tell the difference except by the `controller_response`
message. With `--gate arduino`, `ArduinoGate` ([controller.py:14](../apps/backend/app/worker/controller.py#L14))
talks to the firmware:

| PC → Arduino | Arduino → PC | Effect |
| --- | --- | --- |
| *(port opened, board resets)* | `READY` | Controller waits up to 5 s for this once |
| `OPEN` | `ACK OPEN`, then `GATE OPEN` | Yellow 0.7 s → servo 0° → green |
| `SHOW <top>\|<bottom>` | `ACK SHOW` | LCD shows plate + DITERIMA/DITOLAK/GAGAL BACA for 5 s |
| `STATUS` | `GATE OPEN` / `GATE CLOSED` | — |
| — | `GATE CLOSED` | Sent when the sensor sees the car passed (or 1.5 s with no car) |

---

## 6. The dashboard: polling the API

The browser never calls a model or decides access. It only reads.

| Code | Role |
| --- | --- |
| [lib/anpr/api.ts](../apps/frontend/src/lib/anpr/api.ts) | The only place that calls `fetch`; maps snake_case wire shapes to camelCase; `credentials: "include"` sends the session cookie |
| [lib/anpr/store.tsx](../apps/frontend/src/lib/anpr/store.tsx) | `AnprProvider` polling loop: `/monitor/current` every **500 ms**, failures + gate commands every **5 s**, whitelist every **30 s**; paused when the tab is hidden |
| [src/server.ts](../apps/frontend/src/server.ts) | In Docker, proxies `/api/*` to `API_PROXY_TARGET=http://backend:8000`, so the browser sees one origin |
| [routes/index.tsx](../apps/frontend/src/routes/index.tsx) | Monitor page: live view, current passage, device health |
| [routes/access-log.tsx](../apps/frontend/src/routes/access-log.tsx), [whitelist.tsx](../apps/frontend/src/routes/whitelist.tsx) | Access log and whitelist pages |

When the monitor first shows a decided passage it calls
`POST /passages/{id}/displayed`; the API stores `displayed_at` once. The
**passage latency** is `displayed_at − crossed_at`, the number checked against
the 2,000 ms budget.

The **live view** is separate from passages: the worker's `LiveFrameSender`
([annotate.py:102](../apps/backend/app/worker/annotate.py#L102)) `PUT`s an
annotated JPEG (line, boxes, plate) at ≤5 fps to `/worker/live-frame`; the API
keeps only the latest per camera **in memory**
(`live_frames` in [runtime.py](../apps/backend/app/api/v1/routes/runtime.py)),
and the browser fetches `GET /cameras/CAM-01/live-frame`. It is never stored.

---

## 7. Complete endpoint map

| Method & path | Caller | Handler | Effect |
| --- | --- | --- | --- |
| `GET /worker/config` | worker | `runtime.worker_config` | Camera id, source (clip/nvr/webcam), approach lines |
| `POST /passages` | worker | `passages.start` → `start_passage` | Create passage (`processing`) |
| `POST /passages/{id}/snapshot` | worker | `passages.upload_snapshot` | Save JPEG to `data/snapshots/` |
| `POST /passages/{id}/confirmed-plate` | worker | `record_confirmed_plate` | Decide, maybe issue `GateCommand` |
| `POST /passages/{id}/recognition-failure` | worker | `record_recognition_failure` | `failed` |
| `PUT /worker/live-frame` | worker | `runtime.put_live_frame` | Replace in-memory frame |
| `POST /devices/{id}/heartbeat` | worker, controller | `runtime.heartbeat` | `last_heartbeat`, runtime state |
| `GET /gate-decisions/latest` | controller | `runtime.latest_decision` | Latest outcome for LCD |
| `GET /gate-commands/pending` | controller | `runtime.pending` | `issued` → `delivered` |
| `POST /gate-commands/{id}/ack` | controller | `runtime.acknowledge` | `acknowledged` / `executed` / `failed` |
| `GET /monitor/current` | browser | `monitor_view` | Current + last decided passage, device health |
| `GET /cameras/{id}/live-frame` | browser | `runtime.get_live_frame` | Latest JPEG (404 if >3 s old) |
| `GET /recognition-failures` | browser | `recognition_failures` | Last 100 needing manual check |
| `POST /passages/{id}/displayed` | browser | `runtime.displayed` | Sets `displayed_at` once |
| `GET /snapshots/{id}` | browser | `runtime.snapshot` | Serve snapshot file |
| `GET /gate-commands` | browser | `runtime.commands` | Last 100 commands |
| `GET /passages`, `/passages/{id}`, `/stats/daily` | browser | `access_log.*` | Access log, filters, daily stats |
| `GET/POST/PATCH/DELETE /whitelist…` | browser (writes: Admin) | `whitelist.*` | Whitelist CRUD |
| `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` | browser | `accounts.*` | Session cookie |

All under `/api/v1`. Interactive docs: `http://127.0.0.1:8000/docs`.

---

## 8. Data model

```mermaid
erDiagram
    cameras ||--o{ devices : "has"
    cameras ||--o{ passages : "seen by"
    devices ||--o{ passages : "published"
    snapshots ||--o| passages : "evidence of"
    passages ||--o| gate_commands : "opens gate via"
    users ||--o{ sessions : "signs in"
    whitelist_entries }o..o{ passages : "matched by plate_key (no FK)"

    passages {
        int id PK
        string client_passage_id "unique per device"
        datetime crossed_at "latency start"
        string status "processing|decided|failed|expired"
        string plate
        string plate_key
        float confidence_ocr
        string decision "Diterima|Ditolak"
        string reason
        string failure_type
        json recognition_context
        datetime decided_at
        datetime displayed_at "latency end"
    }
    gate_commands {
        string id PK
        int passage_id FK "unique"
        string gate_id
        string status "issued..executed"
        datetime expires_at
    }
    devices {
        string id PK
        string kind "inference_worker|gate_controller"
        string key_hash
        datetime last_heartbeat
        json metadata_json "health, runtime"
    }
```

### Passage lifecycle

```mermaid
stateDiagram-v2
    [*] --> processing: POST /passages
    processing --> decided: confirmed-plate, conf ≥ 0.70
    processing --> failed: confirmed-plate, conf < 0.70 (LOW_CONFIDENCE)
    processing --> failed: recognition-failure (NO_PLATE_FOUND / PLATE_UNREADABLE)
    processing --> expired: 5 s without closing (TIMED_OUT)
```

---

## 9. One vehicle, start to finish (timing)

| t | Event | Process |
| --- | --- | --- |
| −1.5 s … 0 | Plate read ~every 0.2 s while the car approaches; readings collected | worker |
| **0** | Car centre crosses the approach line → `crossed_at` | worker |
| +~50 ms | `POST /passages`, snapshot upload, `POST confirmed-plate` | worker → API |
| +~60 ms | Whitelist lookup, `Diterima`, `GateCommand` inserted | API → MySQL |
| ≤ +500 ms | Dashboard poll sees it, shows *Diterima*, posts `displayed` | browser |
| ≤ +1 s | Controller poll: LCD `SHOW`, fetch command, ack, `OPEN` | controller → Arduino |
| +~1.2 s | Servo open, green light, `executed` | Arduino |
| later | Car passes HC-SR04 → gate closes on its own | Arduino |

---

## 10. Where to look when…

| You want to change… | Edit |
| --- | --- |
| Which vehicle classes count | `required_classes` in `YoloPaddleAdapter.__init__` ([adapters.py](../apps/backend/app/worker/adapters.py)) |
| How many agreeing frames confirm a plate | `CONFIRMATIONS_REQUIRED` in [burst.py](../apps/backend/app/worker/burst.py) |
| The approach line | `python -m app.cli camera-config --line X1 Y1 X2 Y2 --direction …` |
| The OCR confidence threshold | `OCR_CONFIDENCE_THRESHOLD` env (API side, [config.py](../apps/backend/app/core/config.py)) |
| What gets accepted | `decide_access` ([access_decision.py](../apps/backend/app/services/access_decision.py)) |
| How the gate opens | `cycle` ([controller.py](../apps/backend/app/worker/controller.py)) and `openGate` ([main.cpp](../arduino-gate/src/main.cpp)) |
| Poll rates in the browser | `refresh` effect in [store.tsx](../apps/frontend/src/lib/anpr/store.tsx) |
| The vehicle model itself | [training/train.py](../training/train.py), see [MODEL_CHECKPOINTS.md](MODEL_CHECKPOINTS.md) |
