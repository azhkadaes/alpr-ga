# Gerbang OIKN ALPR

This monorepo implements a one-lane ALPR gate prototype for Windows:

```text
CCTV/RTSP -> Python inference worker -> FastAPI -> MySQL
                                         |  |
                                         |  +-> simulated gate controller
                                         +----> React/Vite dashboard
```

FastAPI is the authority for whitelist lookup, access decisions, persistence,
gate authorization, and retention. The browser renders server results
and never calls a model or calculates an access decision. MySQL is the only
application database in development, tests, and deployment.

## Repository layout

- `apps/backend/app`: FastAPI API, SQLAlchemy models, decision service, worker,
  simulated controller, CLI, retention, and evaluation utilities
- `apps/backend/migrations`: versioned Alembic migrations
- `apps/backend/app/tests`: unit and MySQL integration tests
- `apps/frontend`: React, TanStack Router, and Vite dashboard
- `docs/API_CONTRACT.md`: versioned frontend/backend/device contract
- `docs/CONTRACT_MATRIX.md`: contract-to-code traceability
- `docs/WINDOWS_RUNBOOK.md`: complete Windows setup and operating commands
- `docs/RESEARCH_EVALUATION.md`: detection, OCR, decision, and latency evaluation
- `docker/docker-compose.yml`: MySQL, migration, API, and frontend services

## Implemented behavior

- Exact decision order: `LOW_CONFIDENCE`, `PLATE_NOT_REGISTERED`,
  `ENTRY_DISABLED`, then `WHITELIST_MATCH`
- Compatible successful inference response with only `event`, `log`, and
  `gate_open`; `gate_open` means authorization, not physical execution
- Idempotent worker publishing and controller acknowledgement
- Local accounts with separate Admin and Security Officer permissions
- Separate hashed credentials for workers and gate controllers
- Authenticated snapshots, failure alerts, heartbeats, device health, REST
  polling, and server-side filtering/export
- Simulated inference adapter until trained weights are supplied
- Real YOLOv11/PaddleOCR adapter that requires local weights and NVIDIA support
- Vehicle-local tracking and one event per directional virtual approach-line
  crossing, with at least two matching distinct-frame readings and selected evidence
- Independent visible-page monitor polling at 500 ms, secondary data at 5 s,
  and whitelist at 30 s; current failures stay separate from historical results
- Snapshot retention for 365 days, business records for 730 days, and
  diagnostics for 30 days

## Start on Windows

Follow [the Windows runbook](docs/WINDOWS_RUNBOOK.md). The required order is:

1. Configure `docker/.env` from its example, then start the MySQL/API/frontend
   containers using the runbook. Migrations run before API startup.
2. Bootstrap the initial account and provision worker/controller keys securely.
3. Configure the native Windows worker using `apps/backend/.env.example`.
4. Calibrate the virtual line; install both GPU engines and approved model files
   for real inference, or explicitly enable demo mode for controlled simulation.
5. Start the native worker and the simulated gate controller.

The API refuses to start when the database is not at the current Alembic head.
There is no automatic schema creation or SQLite fallback.

Migration `0005` removes the MVP-deferred `audit_events` and `stream_events`
tables and permanently deletes their existing rows when applied. Back up the
database first if those records need to be retained.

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

Trained vehicle and plate weights are required before real-model accuracy and
end-to-end performance acceptance can be completed. Physical boom-gate hardware,
model training, architecture modification, and multi-camera scaling are outside
this prototype.

See [integration implementation and evidence](docs/INTEGRATION-IMPLEMENTATION.md)
for current software checks and the separate GPU/model/camera qualifications.
