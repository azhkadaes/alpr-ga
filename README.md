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

- `apps/backend/app`: FastAPI API, SQLAlchemy models, decision service, worker,
  simulated controller, CLI, and evaluation utilities
- `apps/backend/migrations`: versioned Alembic migrations
- `apps/backend/app/tests`: unit and MySQL integration tests
- `apps/frontend`: React, TanStack Router, and Vite dashboard
- `docs/API_CONTRACT.md`: versioned frontend/backend/device contract
- `docs/CONTRACT_MATRIX.md`: contract-to-code traceability
- `docs/WINDOWS_RUNBOOK.md`: complete Windows setup and operating commands
- `docs/RESEARCH_EVALUATION.md`: detection, OCR, decision, and latency evaluation
- `docs/CODING_STANDARDS.md`: the rules every change is reviewed against
- `docker/docker-compose.yml`: MySQL, migration, API, and frontend services

## Implemented behavior

- Exact decision order: `LOW_CONFIDENCE`, `PLATE_NOT_REGISTERED`,
  `ENTRY_DISABLED`, then `WHITELIST_MATCH`
- Compatible successful inference response with only `event`, `log`, and
  `gate_open`; `gate_open` means authorization, not physical execution
- Idempotent worker publishing and controller acknowledgement
- Local accounts with separate Admin and Security Officer permissions, created
  and changed with `python -m app.cli`
- Separate hashed credentials for workers and gate controllers, issued with
  `python -m app.cli device`
- Authenticated snapshots, failure alerts, heartbeats, device health, REST
  polling, and server-side filtering
- Simulated inference adapter until trained weights are supplied
- Real YOLOv11/PaddleOCR adapter that requires local weights and NVIDIA support
- Vehicle-local tracking and one event per directional virtual approach-line
  crossing, with at least two matching distinct-frame readings and selected evidence
- Independent visible-page monitor polling at 500 ms, secondary data at 5 s,
  and whitelist at 30 s; current failures stay separate from historical results

## Roles and permissions

| Operation | Admin | Security Officer |
| --- | --- | --- |
| Monitor the current passage, recognition failures and device health | Yes | Yes |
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

## Start on Windows

Follow [the Windows runbook](docs/WINDOWS_RUNBOOK.md). The required order is:

1. Configure `docker/.env` from its example, then start the MySQL/API/frontend
   containers using the runbook. Migrations run before API startup.
2. Bootstrap the initial account and provision worker/controller keys securely.
3. Configure the native Windows worker using `apps/backend/.env.example`.
4. Calibrate the virtual line; install both GPU engines and approved model files
   for real inference, or run the simulated worker without a GPU.
5. Start the native worker and the simulated gate controller.

The API refuses to start when the database is not at the current Alembic head.
There is no automatic schema creation or SQLite fallback.

The schema is one initial migration, `apps/backend/migrations/versions/0001_initial.py`.
Until the integration branch is merged, schema changes amend that migration
rather than adding new ones. A database created before it existed can't be
upgraded: back up anything worth keeping (such as whitelist entries), then drop
and recreate the database and run `alembic upgrade head`.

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

Each model's source, hash and qualification status is in
[the model checkpoint register](docs/MODEL_CHECKPOINTS.md); the tested GPU
runtime is in [the Windows runbook](docs/WINDOWS_RUNBOOK.md#real-inference).
