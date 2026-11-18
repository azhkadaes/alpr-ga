from datetime import datetime, timezone
from sqlalchemy import CheckConstraint, Double, ForeignKey, JSON, String, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase):
    type_annotation_map = {datetime: DATETIME(fsp=6)}

class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'security_officer')", name="ck_users_role"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), default="security_officer", server_default="security_officer")
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

class Session(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(default=None)

class Camera(Base):
    __tablename__ = "cameras"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    source_ref: Mapped[str] = mapped_column(String(120), default="CCTV_SOURCE")
    active: Mapped[bool] = mapped_column(default=True)
    config: Mapped[dict] = mapped_column(JSON, default=dict)

class Device(Base):
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.id"), index=True)
    gate_id: Mapped[str] = mapped_column(String(80), default="GATE-01")
    kind: Mapped[str] = mapped_column(String(30))
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    active: Mapped[bool] = mapped_column(default=True)
    last_heartbeat: Mapped[datetime | None] = mapped_column(default=None)
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)

class Whitelist(Base):
    __tablename__ = "whitelist_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    nomor_pelat: Mapped[str] = mapped_column(String(15), unique=True)
    plate_key: Mapped[str] = mapped_column(String(15), unique=True)
    nama_pemilik: Mapped[str] = mapped_column(String(80))
    status: Mapped[bool] = mapped_column(default=True)
    catatan: Mapped[str | None] = mapped_column(String(140), default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

class Snapshot(Base):
    __tablename__ = "snapshots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    filename: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

class Passage(Base):
    """One vehicle crossing the approach line, from its start to its access decision or recognition failure.

    A passage is decided when it has an access decision. It is failed when the
    worker reports a recognition failure or its confirmed plate was read below the
    OCR confidence threshold (failure type LOW_CONFIDENCE, plate kept), and expired
    when it was not completed within the timeout (failure type TIMED_OUT). Failed
    and expired passages are both recognition failures and need manual handling.
    """
    __tablename__ = "passages"
    __table_args__ = (UniqueConstraint("device_id", "client_passage_id"),
                      UniqueConstraint("snapshot_id", name="uq_passages_snapshot_id"),
                      CheckConstraint("status IN ('processing', 'decided', 'failed', 'expired')",
                                      name="ck_passages_status"))
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.id"), index=True)
    client_passage_id: Mapped[str] = mapped_column(String(80))
    # The worker's frame time; passage latency starts here (ADR 0001).
    crossed_at: Mapped[datetime] = mapped_column(index=True)
    status: Mapped[str] = mapped_column(String(20), default="processing")
    snapshot_id: Mapped[str | None] = mapped_column(ForeignKey("snapshots.id"), default=None)
    plate: Mapped[str | None] = mapped_column(String(15), index=True, default=None)
    plate_key: Mapped[str | None] = mapped_column(String(15), index=True, default=None)
    raw_ocr_text: Mapped[str | None] = mapped_column(String(64), default=None)
    confidence_ocr: Mapped[float | None] = mapped_column(Double, default=None)
    confidence_detection: Mapped[float | None] = mapped_column(Double, default=None)
    model_version: Mapped[str | None] = mapped_column(String(100), default=None)
    confidence_threshold: Mapped[float | None] = mapped_column(Double, default=None)
    decision: Mapped[str | None] = mapped_column(String(20), index=True, default=None)
    reason: Mapped[str | None] = mapped_column(String(40), default=None)
    owner_name: Mapped[str | None] = mapped_column(String(80), default=None)
    failure_type: Mapped[str | None] = mapped_column(String(40), default=None)
    recognition_context: Mapped[dict | None] = mapped_column(JSON, default=None)
    received_at: Mapped[datetime] = mapped_column(default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(default=None)
    displayed_at: Mapped[datetime | None] = mapped_column(default=None)

class GateCommand(Base):
    __tablename__ = "gate_commands"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    passage_id: Mapped[int] = mapped_column(ForeignKey("passages.id"), unique=True)
    gate_id: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(30), default="issued")
    expires_at: Mapped[datetime] = mapped_column(index=True)
    issued_at: Mapped[datetime] = mapped_column(default=utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(default=None)
    acknowledged_at: Mapped[datetime | None] = mapped_column(default=None)
    executed_at: Mapped[datetime | None] = mapped_column(default=None)
    controller_id: Mapped[str | None] = mapped_column(String(80), default=None)
    controller_response: Mapped[str | None] = mapped_column(String(255), default=None)
