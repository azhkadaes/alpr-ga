from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30))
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
    nama_pemilik: Mapped[str] = mapped_column(String(80))
    status: Mapped[bool] = mapped_column(default=True)
    catatan: Mapped[str | None] = mapped_column(String(140), default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(default=None)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

class Snapshot(Base):
    __tablename__ = "snapshots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    filename: Mapped[str] = mapped_column(String(80))
    sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(index=True)
    expired: Mapped[bool] = mapped_column(default=False)

class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (UniqueConstraint("device_id", "client_event_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    client_event_id: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    status: Mapped[str] = mapped_column(String(30), default="processing")

class Inference(Base):
    __tablename__ = "inference_events"
    __table_args__ = (UniqueConstraint("device_id", "client_event_id"), UniqueConstraint("device_id", "idempotency_key"))
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), index=True)
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.id"), index=True)
    client_event_id: Mapped[str] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(80))
    payload_hash: Mapped[str] = mapped_column(String(64))
    plate: Mapped[str] = mapped_column(String(15), index=True)
    confidence_ocr: Mapped[float] = mapped_column(Float)
    confidence_detection: Mapped[float] = mapped_column(Float)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)
    received_at: Mapped[datetime] = mapped_column(default=utcnow)
    response_ms: Mapped[int] = mapped_column(Integer)
    snapshot_url: Mapped[str] = mapped_column(String(512))
    model_version: Mapped[str] = mapped_column(String(100))
    threshold: Mapped[float] = mapped_column(Float)

class AccessLog(Base):
    __tablename__ = "access_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    inference_id: Mapped[int] = mapped_column(ForeignKey("inference_events.id"), unique=True)
    whitelist_verified: Mapped[bool] = mapped_column(Boolean)
    owner_name: Mapped[str | None] = mapped_column(String(80))
    decision: Mapped[str] = mapped_column(String(20), index=True)
    reason: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    displayed_at: Mapped[datetime | None] = mapped_column(default=None)

class Failure(Base):
    __tablename__ = "inference_failures"
    __table_args__ = (UniqueConstraint("device_id", "client_event_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    camera_id: Mapped[str] = mapped_column(String(80))
    client_event_id: Mapped[str] = mapped_column(String(80))
    failure_type: Mapped[str] = mapped_column(String(40))
    detection_status: Mapped[str] = mapped_column(String(40))
    ocr_status: Mapped[str] = mapped_column(String(40))
    snapshot_url: Mapped[str | None] = mapped_column(String(512), default=None)
    response_ms: Mapped[int] = mapped_column(default=0)
    timestamp: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    manual_verification_required: Mapped[bool] = mapped_column(default=True)
    payload_hash: Mapped[str] = mapped_column(String(64))

class GateCommand(Base):
    __tablename__ = "gate_commands"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    inference_id: Mapped[int] = mapped_column(ForeignKey("inference_events.id"), unique=True)
    gate_id: Mapped[str] = mapped_column(String(80), index=True)
    status: Mapped[str] = mapped_column(String(30), default="issued")
    expires_at: Mapped[datetime] = mapped_column(index=True)
    issued_at: Mapped[datetime] = mapped_column(default=utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(default=None)
    acknowledged_at: Mapped[datetime | None] = mapped_column(default=None)
    executed_at: Mapped[datetime | None] = mapped_column(default=None)
    controller_id: Mapped[str | None] = mapped_column(String(80), default=None)
    controller_response: Mapped[str | None] = mapped_column(String(255), default=None)

class Audit(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity: Mapped[str] = mapped_column(String(100))
    timestamp: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)

class StreamEvent(Base):
    __tablename__ = "stream_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    timestamp: Mapped[datetime] = mapped_column(default=utcnow, index=True)

