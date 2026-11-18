import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from sqlalchemy import select
from app.core.config import settings
from app.core.http import fail
from app.db.models import AccessLog, Detection, Device, Failure, GateCommand, Inference, Whitelist, utcnow
from app.services.inference.decision import normalize_plate, plate_key, is_valid_plate, evaluate_inference

def iso(value):
    return value.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z") if value else None

def record(row, exclude=()):
    return {c.name: iso(v) if isinstance(v, datetime) else v for c in row.__table__.columns
            if c.name not in exclude for v in [getattr(row, c.name)]}

def payload_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def wire_event(db, event):
    detection = db.get(Detection, event.detection_id)
    data = {k: iso(getattr(event, k)) if k == "timestamp" else getattr(event, k)
            for k in ("id", "plate", "confidence_ocr", "confidence_detection", "timestamp", "response_ms")}
    data["camera_id"] = detection.camera_id
    data["snapshot_url"] = f"/api/v1/snapshots/{detection.snapshot_id}" if detection.snapshot_id else ""
    return data

def wire_failure(db, row):
    detection = db.get(Detection, row.detection_id)
    data = record(row, ("payload_hash", "detection_id"))
    data["detection_id"] = row.detection_id
    data["camera_id"] = detection.camera_id
    data["snapshot_url"] = f"/api/v1/snapshots/{detection.snapshot_id}" if detection.snapshot_id else None
    return data

def wire_log(db, log, event):
    data = wire_event(db, event)
    data.update(id=log.id, inference_id=event.id, whitelist_verified=log.whitelist_verified,
                owner_name=log.owner_name, decision=log.decision, reason=log.reason)
    return data

def result(db, event):
    log = db.scalar(select(AccessLog).where(AccessLog.inference_id == event.id))
    return {"event": wire_event(db, event), "log": wire_log(db, log, event), "gate_open": log.decision == "Diterima"}

def lock_device(db, device):
    return db.scalar(select(Device).where(Device.id == device.id).with_for_update())

def start_detection(db, device, payload):
    lock_device(db, device)
    if payload.camera_id != device.camera_id:
        fail(403, "FORBIDDEN", "Camera does not belong to this device")
    row = db.scalar(select(Detection).where(Detection.device_id == device.id,
        Detection.client_event_id == payload.client_event_id).with_for_update())
    context = payload.recognition_context.model_dump(mode="json") if payload.recognition_context else None
    if context and context["source"] == "simulated" and not settings.demo_mode:
        fail(403, "FORBIDDEN", "Simulated worker requires demo mode")
    if row and row.recognition_context != context:
        fail(409, "IDEMPOTENCY_CONFLICT", "Detection already has different recognition evidence")
    if not row:
        row = Detection(device_id=device.id, camera_id=device.camera_id,
                        client_event_id=payload.client_event_id, recognition_context=context)
        db.add(row)
        db.flush()
    return {"detection_id": row.id, "status": row.status}

def ingest(db, device, payload, *, dashboard_simulation=False):
    device = lock_device(db, device)
    detection = db.scalar(select(Detection).where(Detection.id == payload.detection_id).with_for_update())
    if not detection or detection.device_id != device.id:
        fail(404, "NOT_FOUND", "Detection not found for this device", "detection_id")
    fingerprint = payload_hash(payload.model_dump(mode="json"))
    existing = db.scalar(select(Inference).where(Inference.detection_id == detection.id))
    if existing:
        if existing.payload_hash != fingerprint:
            fail(409, "IDEMPOTENCY_CONFLICT", "Detection already has a different inference result")
        return result(db, existing)
    if db.scalar(select(Failure).where(Failure.detection_id == detection.id)):
        fail(409, "EVENT_CLOSED", "Failed detection cannot authorize access")
    if detection.status != "processing" or (utcnow() - detection.started_at).total_seconds() > settings.inference_event_timeout_seconds:
        fail(409, "EVENT_CLOSED", "Detection expired or already completed; manual verification required")
    plate = normalize_plate(payload.plate)
    if not is_valid_plate(plate):
        fail(422, "INVALID_PLATE_FORMAT", "Format pelat tidak valid", "plate")
    canonical_key = plate_key(plate)
    if not dashboard_simulation:
        context = detection.recognition_context or {}
        readings = context.get("readings", [])
        counts = Counter(plate_key(r["plate"]) for r in readings)
        matching = [r for r in readings if plate_key(r["plate"]) == canonical_key]
        selected = next((r for r in matching if r["frame_id"] == context.get("selected_frame_id")), None)
        if (len(matching) < 2 or selected is None
                or any(count >= len(matching) for key, count in counts.items() if key != canonical_key)
                or datetime.fromisoformat(selected["timestamp"]) != payload.timestamp
                or abs(selected["confidence_ocr"] - payload.confidence_ocr) > 1e-6
                or abs(selected["confidence_detection"] - payload.confidence_detection) > 1e-6):
            fail(422, "INSUFFICIENT_CONFIRMATION", "Two matching frames and the selected observation are required")
        if context.get("source") == "simulated" and not settings.demo_mode:
            fail(403, "FORBIDDEN", "Simulated worker requires demo mode")
    elif not settings.demo_mode:
        fail(403, "FORBIDDEN", "Dashboard simulation requires demo mode")
    match = db.scalar(select(Whitelist).where(Whitelist.plate_key == canonical_key, Whitelist.deleted_at.is_(None)).with_for_update())
    decision = evaluate_inference(payload, {canonical_key: match} if match else {})
    event = Inference(detection_id=detection.id, payload_hash=fingerprint,
        plate=plate, plate_key=canonical_key,
        confidence_ocr=payload.confidence_ocr,
        confidence_detection=payload.confidence_detection, timestamp=payload.timestamp.replace(tzinfo=None),
        response_ms=payload.response_ms,
        model_version=payload.model_version or settings.model_version, threshold=settings.ocr_confidence_threshold,
        raw_ocr_text=payload.raw_ocr_text, detection_threshold=payload.detection_threshold)
    db.add(event)
    db.flush()
    log = AccessLog(inference_id=event.id, **decision)
    db.add(log)
    db.flush()
    detection.status = "completed"
    age = (utcnow() - event.timestamp).total_seconds()
    if log.decision == "Diterima" and 0 <= age <= settings.gate_command_ttl_seconds:
        command = GateCommand(id=str(uuid4()), inference_id=event.id, gate_id=device.gate_id,
                              expires_at=utcnow() + timedelta(seconds=settings.gate_command_ttl_seconds))
        db.add(command)
        db.flush()
    response = result(db, event)
    return response

def report_failure(db, device, payload):
    lock_device(db, device)
    detection = db.scalar(select(Detection).where(Detection.id == payload.detection_id).with_for_update())
    if not detection or detection.device_id != device.id:
        fail(404, "NOT_FOUND", "Detection not found for this device", "detection_id")
    fingerprint = payload_hash(payload.model_dump(mode="json"))
    old = db.scalar(select(Failure).where(Failure.detection_id == detection.id))
    if old:
        if old.payload_hash != fingerprint:
            fail(409, "IDEMPOTENCY_CONFLICT", "Detection already has a different failure result")
        return wire_failure(db, old)
    if db.scalar(select(Inference).where(Inference.detection_id == detection.id)):
        fail(409, "EVENT_CLOSED", "Inference already completed")
    if detection.status != "processing" and detection.status != "timed_out":
        fail(409, "EVENT_CLOSED", "Detection is already closed")
    values = payload.model_dump()
    values["timestamp"] = payload.timestamp.replace(tzinfo=None)
    row = Failure(**values, payload_hash=fingerprint)
    db.add(row)
    detection.status = "failed"
    db.flush()
    data = wire_failure(db, row)
    return data

def expire_pending(db):
    now = utcnow()
    for device in db.scalars(select(Device).order_by(Device.id).with_for_update()):
        if device.kind == "inference_worker":
            stale = device.last_heartbeat is None or (now - device.last_heartbeat).total_seconds() > settings.worker_stale_after_seconds
            health = "disconnected" if stale else "online"
            if device.metadata_json.get("health") != health:
                device.metadata_json = {**device.metadata_json, "health": health}
            for d in db.scalars(select(Detection).where(Detection.device_id == device.id, Detection.status == "processing",
                                  Detection.started_at < now - timedelta(seconds=settings.inference_event_timeout_seconds)).with_for_update()):
                d.status = "timed_out"
                row = Failure(detection_id=d.id,
                    failure_type="WORKER_TIMEOUT", detection_status="detected", ocr_status="timeout", payload_hash="timeout")
                db.add(row)
                db.flush()
    for cmd in db.scalars(select(GateCommand).where(GateCommand.status.in_(["issued", "delivered", "acknowledged"]), GateCommand.expires_at <= now).with_for_update()):
        cmd.status = "expired"
