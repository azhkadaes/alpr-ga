import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.api.v1.routes import access_log, accounts, passages, runtime, whitelist
from app.core.config import settings, BACKEND_ROOT
from app.db.session import engine
from app.services.maintenance import tick

logger = logging.getLogger("alpr")

@asynccontextmanager
async def lifespan(app):
    # Migrations are explicit; never create schema implicitly on API startup.
    alembic = Config(str(BACKEND_ROOT / "alembic.ini"))
    expected_revision = ScriptDirectory.from_config(alembic).get_current_head()
    with engine.connect() as connection:
        if connection.scalar(text("SELECT version_num FROM alembic_version")) != expected_revision:
            raise RuntimeError("Run alembic upgrade head before starting the API")
    async def monitor():
        while True:
            try:
                await asyncio.to_thread(tick)
            except Exception:
                logger.error("Maintenance tick failed; check database availability")
            await asyncio.sleep(1)
    task = asyncio.create_task(monitor())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task

app = FastAPI(title="Gerbang OIKN API", version="1.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_credentials=True,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Content-Type", "X-Device-Key", "Idempotency-Key"])

@app.exception_handler(HTTPException)
async def http_error(request: Request, exc):
    body = exc.detail if isinstance(exc.detail, dict) and "error" in exc.detail else {"error": {"code": "NOT_FOUND" if exc.status_code == 404 else "REQUEST_ERROR", "message": str(exc.detail), "field": None}}
    return JSONResponse(body, status_code=exc.status_code)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc):
    field = str(exc.errors()[0]["loc"][-1]) if exc.errors() else None
    return JSONResponse({"error": {"code": "VALIDATION_ERROR", "message": "Invalid request data", "field": field}}, status_code=400)

@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc):
    return JSONResponse({"error": {"code": "CONFLICT", "message": "Request conflicts with existing data", "field": None}}, status_code=409)

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc):
    logger.error("Request failed: %s", type(exc).__name__)
    return JSONResponse({"error": {"code": "INTERNAL_ERROR", "message": "Internal server error", "field": None}}, status_code=500)

for router in (accounts.router, passages.router, access_log.router, whitelist.router, runtime.router):
    app.include_router(router, prefix="/api/v1")

@app.get("/health/live")
def health_live():
    return {"status": "ok"}

@app.get("/health/ready")
@app.get("/health", include_in_schema=False)
def health_ready():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok"}
