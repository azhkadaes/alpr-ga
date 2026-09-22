from pathlib import Path
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "mysql+pymysql://alpr:alpr@127.0.0.1:3306/alpr"
    allowed_origins: list[str] = ["http://localhost:5173"]
    session_cookie_name: str = "alpr_session"
    session_ttl_seconds: int = Field(28800, ge=60)
    cookie_secure: bool = True
    snapshot_storage_path: Path = Path("data/snapshots")
    snapshot_retention_days: int = Field(365, ge=1)
    record_retention_days: int = Field(730, ge=1)
    diagnostic_retention_days: int = Field(30, ge=1)
    ocr_confidence_threshold: float = Field(0.70, ge=0, le=1)
    worker_heartbeat_interval_seconds: int = Field(10, ge=1)
    worker_stale_after_seconds: int = Field(30, ge=2)
    inference_event_timeout_seconds: int = Field(5, ge=1)
    gate_command_ttl_seconds: int = Field(10, ge=1)
    model_version: str = "simulated-v1"
    demo_mode: bool = False

    @field_validator("database_url")
    @classmethod
    def mysql_only(cls, value):
        if not value.startswith("mysql+pymysql://"):
            raise ValueError("DATABASE_URL must use mysql+pymysql; no SQLite fallback")
        return value


settings = Settings()
