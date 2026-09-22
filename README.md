# Gerbang OIKN

This repository is organized as a lightweight monorepo for the gate access stack.

## Structure

- apps/frontend — TanStack + React dashboard
- apps/backend — FastAPI API server
- docs — shared API contract and product specification
- docker — container setup

## Local dev

```bash
# frontend
npm install --prefix apps/frontend
npm --prefix apps/frontend run dev

# backend
python -m venv .venv
. .venv/Scripts/activate
pip install -r apps/backend/requirements.txt
uvicorn app.main:app --reload --app-dir apps/backend
```
