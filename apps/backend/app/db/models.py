from datetime import datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, DateTime, Double, ForeignKey, Integer, JSON, String, UniqueConstraint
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
    expires_at: Mapped[datetime] = mapped_column(index=True)
    expired: Mapped[bool] = mapped_column(default=False)

class Detection(Base):
    __tablename__ = "detections"
    __table_args__ = (UniqueConstraint("device_id", "client_event_id"),
                      UniqueConstraint("snapshot_id", name="uq_detections_snapshot_id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"))
    camera_id: Mapped[str] = mapped_column(ForeignKey("cameras.id"), index=True)
    snapshot_id: Mapped[str | None] = mapped_column(ForeignKey("snapshots.id", name="fk_detections_snapshot_id_snapshots"), default=None)
    client_event_id: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    status: Mapped[str] = mapped_column(String(30), default="processing")
    recognition_context: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)

class Inference(Base):
    __tablename__ = "inference_events"
    __table_args__ = (UniqueConstraint("detection_id", name="uq_inference_events_detection_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id", name="fk_inference_events_detection_id_detections"))
    payload_hash: Mapped[str] = mapped_column(String(64))
    plate: Mapped[str] = mapped_column(String(15), index=True)
    plate_key: Mapped[str] = mapped_column(String(15), index=True)
    raw_ocr_text: Mapped[str | None] = mapped_column(String(64), default=None)
    confidence_ocr: Mapped[float] = mapped_column(Double)
    confidence_detection: Mapped[float] = mapped_column(Double)
    detection_threshold: Mapped[float | None] = mapped_column(Double, default=None)
    timestamp: Mapped[datetime] = mapped_column(DATETIME(fsp=6), index=True)
    received_at: Mapped[datetime] = mapped_column(default=utcnow)
    response_ms: Mapped[int] = mapped_column(Integer)
    model_version: Mapped[str] = mapped_column(String(100))
    threshold: Mapped[float] = mapped_column(Double)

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
    __table_args__ = (UniqueConstraint("detection_id", name="uq_inference_failures_detection_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    detection_id: Mapped[int] = mapped_column(ForeignKey("detections.id", name="fk_inference_failures_detection_id_detections"))
    failure_type: Mapped[str] = mapped_column(String(40))
    detection_status: Mapped[str] = mapped_column(String(40))
    ocr_status: Mapped[str] = mapped_column(String(40))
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
