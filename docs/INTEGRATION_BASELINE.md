# Ka-ALPR integration baseline

Date: 2026-09-28 (Asia/Makassar)
Session: 01 — baseline and migration preflight
Repository: D:/oikn/alpr-ga
Branch and commit: main at e51a19f52b139d735b33a4bcb52dafd34402af3e

## Scope and preservation

This report records the state before model integration. The repository already had staged and unstaged changes; this session did not reset, rebase, commit, or edit application source. The list below is the Git working-tree state before this report was created. The applicable AGENTS.md warns against rewriting history on the Lovable-connected branch.

## Migration and database

- Alembic chain: 0001_initial -> 0002_precision -> 0003_observation_provenance. Alembic reports 0003 as head.
- Migration 0003 is currently untracked in Git. It adds nullable raw_ocr_text and detection_threshold columns to inference_events and matches the current SQLAlchemy model. Reconcile this existing migration before proposing 0004.
- Dedicated local MySQL database: alpr_test. Backend tests applied migrations through 0003 and left 14 tables. The fixture clears application rows between tests; never point it at a non-test database.
- Local Laragon server reports MySQL 8.0.30. The documented Compose service is MySQL 8.4, so deployment-version compatibility remains a separate check.
- Outside pytest, Alembic needs DATABASE_URL set to the test connection. Pytest reads ALPR_TEST_DATABASE_URL and sets DATABASE_URL in its conftest.

## Baseline checks

| Check | Result | Notes |
| --- | --- | --- |
| Backend decision unit tests | Passed: 7 | Default pytest cache directory was not writable; one cache warning. |
| Full backend suite with dedicated alpr_test | Passed: 18 | Two dependency deprecation warnings. Used a fresh writable pytest --basetemp and disabled cacheprovider. |
| Frontend typecheck | Passed | npm typecheck. |
| Frontend lint | Passed with 3 warnings | Existing react-refresh warnings in button.tsx:49, store.tsx:267, and theme.tsx:30. No errors. |
| Frontend production build | Passed | Generated routeTree.gen.ts hash did not change. |
| Git diff whitespace checks | Passed | No whitespace errors in staged or unstaged diff. |

The first full backend attempt could not create pytest's default directory under the Windows user temp folder. That was an environment-permission failure during fixture setup, before an application assertion. The rerun passed using a new writable --basetemp directory and -p no:cacheprovider. The build produced generated output only; no tracked source file changed in this session.

## Integration readiness and next dependency

No Ka camera fixtures, plate-detector weights, or OCR field measurements were added in this session. Session 02 needs the agreed camera, collection window, secure storage location, and retention before capturing permissioned RTSP frames. Model selection and real-world authorization remain unverified.

## Pre-existing Git working tree

The following status entries predate model integration and this report:
    M  .gitignore
    MM README.md
    AM apps/backend/.env.example
    M  apps/backend/alembic.ini
     M apps/backend/app/api/v1/routes/README.md
    A  apps/backend/app/api/v1/routes/accounts.py
    D  apps/backend/app/api/v1/routes/inferences.py
    D  apps/backend/app/api/v1/routes/logs.py
    AM apps/backend/app/api/v1/routes/records.py
    AM apps/backend/app/api/v1/routes/runtime.py
    D  apps/backend/app/api/v1/routes/stats.py
    D  apps/backend/app/api/v1/routes/whitelist.py
    A  apps/backend/app/cli.py
    A  apps/backend/app/core/auth.py
    MM apps/backend/app/core/config.py
     D apps/backend/app/core/errors.py
    A  apps/backend/app/core/http.py
    D  apps/backend/app/core/security.py
    MM apps/backend/app/db/models.py
    A  apps/backend/app/evaluation.py
    MM apps/backend/app/main.py
     D apps/backend/app/schemas/models.py
    AM apps/backend/app/schemas/requests.py
    AM apps/backend/app/services/events.py
    MM apps/backend/app/services/inference/decision.py
    AM apps/backend/app/services/maintenance.py
    A  apps/backend/app/tests/conftest.py
    AM apps/backend/app/tests/test_api.py
    A  apps/backend/app/tests/test_decision.py
    A  apps/backend/app/worker/__init__.py
    AM apps/backend/app/worker/adapters.py
    A  apps/backend/app/worker/capture.py
    A  apps/backend/app/worker/controller.py
    A  apps/backend/app/worker/publisher.py
    AM apps/backend/app/worker/run.py
    A  apps/backend/migrations/versions/0002_precision.py
    A  apps/backend/pytest.ini
    A  apps/backend/requirements-worker.txt
     M apps/backend/requirements.txt
    M  apps/frontend/.prettierrc
    M  apps/frontend/Dockerfile
     D apps/frontend/bunfig.toml
    A  apps/frontend/package-lock.json
    MM apps/frontend/package.json
    AM apps/frontend/src/components/anpr/administration.tsx
    M  apps/frontend/src/components/anpr/indicators.tsx
    A  apps/frontend/src/components/anpr/snapshot-image.tsx
    MM apps/frontend/src/components/app-shell.tsx
     D apps/frontend/src/components/ui/separator.tsx
     D apps/frontend/src/components/ui/sidebar.tsx
     D apps/frontend/src/components/ui/tooltip.tsx
     D apps/frontend/src/hooks/use-mobile.tsx
    MM apps/frontend/src/lib/anpr/README.md
    MM apps/frontend/src/lib/anpr/api.ts
    MM apps/frontend/src/lib/anpr/evaluate.ts
    D  apps/frontend/src/lib/anpr/seed.ts
    MM apps/frontend/src/lib/anpr/store.tsx
    M  apps/frontend/src/lib/anpr/types.ts
    M  apps/frontend/src/lib/format.ts
     M apps/frontend/src/routeTree.gen.ts
    M  apps/frontend/src/routes/__root.tsx
    M  apps/frontend/src/routes/index.tsx
    M  apps/frontend/src/routes/logs.tsx
    MM apps/frontend/src/routes/whitelist.tsx
    M  apps/frontend/tsconfig.json
    M  apps/frontend/vite.config.ts
     D bun.lock
    M  docker/docker-compose.yml
    MM docs/API_CONTRACT.md
    AM docs/CONTRACT_MATRIX.md
    A  docs/RESEARCH_EVALUATION.md
    A  docs/UAT_CHECKLIST.md
    AM docs/WINDOWS_RUNBOOK.md
     M package.json
    ?? apps/backend/migrations/versions/0003_observation_provenance.py
    ?? apps/backend/requirements-dev.txt
    ?? apps/frontend/src/routes/admin.tsx
