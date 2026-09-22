from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import inferences, logs, stats, whitelist
from app.core.config import settings

app = FastAPI(
    title="Gerbang OIKN API",
    version="1.0.0",
    description="Backend for ANPR gate access monitoring and whitelist management.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Device-Key"],
)

app.include_router(inferences.router, prefix="/api/v1", tags=["inferences"])
app.include_router(logs.router, prefix="/api/v1", tags=["logs"])
app.include_router(stats.router, prefix="/api/v1", tags=["stats"])
app.include_router(whitelist.router, prefix="/api/v1", tags=["whitelist"])


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
