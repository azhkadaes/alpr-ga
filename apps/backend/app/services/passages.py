"""The worker's passage protocol: start a passage, then close it with a confirmed plate or a recognition failure.

Every call is idempotent per client passage id: republishing the same values
returns the same outcome, and different values for a closed passage are rejected.
"""
from datetime import timedelta
from uuid import uuid4
from sqlalchemy import select
from app.core.config import settings
from app.core.http import fail
from app.db.models import Device, GateCommand, Passage, Whitelist, utcnow
from app.services.access_decision import decide_access, is_valid_plate, normalize_plate, plate_key


def outcome(db, passage):
    command = db.scalar(select(GateCommand.id).where(GateCommand.passage_id == passage.id))
    return {"passage_id": passage.id, "status": passage.status, "decision": passage.decision,
            "reason": passage.reason, "owner_name": passage.owner_name,
            "failure_type": passage.failure_type, "gate_command_issued": command is not None}


def lock_device(db, device):
    # Serialises one worker's publishing so concurrent retries cannot both insert.
    return db.scalar(select(Device).where(Device.id == device.id).with_for_update())


def worker_passage(db, device, passage_id):
    passage = db.scalar(select(Passage).where(Passage.id == passage_id).with_for_update())
    if not passage or passage.device_id != device.id:
        fail(404, "NOT_FOUND", "Passage not found for this device", "passage_id")
    return passage


def timed_out(passage):
    return (utcnow() - passage.received_at).total_seconds() > settings.passage_timeout_seconds


def start_passage(db, device, payload):
    lock_device(db, device)
    if payload.camera_id != device.camera_id:
        fail(403, "FORBIDDEN", "Camera does not belong to this device")
    crossed_at = payload.crossed_at.replace(tzinfo=None)
    passage = db.scalar(select(Passage).where(Passage.device_id == device.id,
        Passage.client_passage_id == payload.client_passage_id))
    if passage and passage.crossed_at != crossed_at:
        fail(409, "IDEMPOTENCY_CONFLICT", "Passage already started with a different crossing time")
    if not passage:
        passage = Passage(device_id=device.id, camera_id=device.camera_id,
                          client_passage_id=payload.client_passage_id, crossed_at=crossed_at)
        db.add(passage)
        db.flush()
    return outcome(db, passage)


def record_confirmed_plate(db, device, passage_id, payload):
    device = lock_device(db, device)
    passage = worker_passage(db, device, passage_id)
    plate = normalize_plate(payload.plate)
    confirmed = {"plate": plate, "raw_ocr_text": payload.raw_ocr_text, "confidence_ocr": payload.confidence_ocr,
               "confidence_detection": payload.confidence_detection, "model_version": payload.model_version,
               "recognition_context": payload.recognition_context.model_dump(mode="json")}
    # Only a confirmed plate sets the plate, so the passage is already closed with one: decided, or low confidence.
    if passage.plate is not None:
        if any(getattr(passage, name) != value for name, value in confirmed.items()):
            fail(409, "IDEMPOTENCY_CONFLICT", "Passage already has a different confirmed plate")
        return outcome(db, passage)
    if passage.status != "processing" or timed_out(passage):
        fail(409, "PASSAGE_CLOSED", "Passage is already a recognition failure; manual handling required")
    if not is_valid_plate(plate):
        fail(422, "INVALID_PLATE_FORMAT", "Format pelat tidak valid", "plate")
    # The two-frame confirmation is the worker's rule; a published plate is already confirmed.
    for name, value in confirmed.items():
        setattr(passage, name, value)
    passage.plate_key = plate_key(plate)
    passage.confidence_threshold = settings.ocr_confidence_threshold
    passage.decided_at = utcnow()
    # The system decides only on plates it read confidently. Below the threshold the passage goes to the
    # security officer as a recognition failure, keeping the plate so the officer can see what was read.
    if payload.confidence_ocr < settings.ocr_confidence_threshold:
        passage.status, passage.failure_type = "failed", "LOW_CONFIDENCE"
    else:
        entry = db.scalar(select(Whitelist).where(Whitelist.plate_key == passage.plate_key,
                                                  Whitelist.deleted_at.is_(None)).with_for_update())
        for name, value in decide_access(entry).items():
            setattr(passage, name, value)
        passage.status = "decided"
        # A gate command for a vehicle that crossed long ago could open the gate for the next one.
        age = (passage.decided_at - passage.crossed_at).total_seconds()
        if passage.decision == "Diterima" and 0 <= age <= settings.gate_command_ttl_seconds:
            db.add(GateCommand(id=str(uuid4()), passage_id=passage.id, gate_id=device.gate_id,
                               expires_at=utcnow() + timedelta(seconds=settings.gate_command_ttl_seconds)))
    db.flush()
    return outcome(db, passage)


def record_recognition_failure(db, device, passage_id, payload):
    lock_device(db, device)
    passage = worker_passage(db, device, passage_id)
    context = payload.recognition_context.model_dump(mode="json")
    if passage.status == "failed":
        if passage.failure_type != payload.failure_type or passage.recognition_context != context:
            fail(409, "IDEMPOTENCY_CONFLICT", "Passage already has a different recognition failure")
        return outcome(db, passage)
    if passage.status != "processing" or timed_out(passage):
        fail(409, "PASSAGE_CLOSED", "Passage is already closed")
    passage.failure_type = payload.failure_type
    passage.recognition_context = context
    passage.status = "failed"
    passage.decided_at = utcnow()
    db.flush()
    return outcome(db, passage)


def expire_pending(db):
    now = utcnow()
    for device in db.scalars(select(Device).order_by(Device.id).with_for_update()):
        if device.kind == "inference_worker":
            stale = device.last_heartbeat is None or (now - device.last_heartbeat).total_seconds() > settings.worker_stale_after_seconds
            health = "disconnected" if stale else "online"
            if device.metadata_json.get("health") != health:
                device.metadata_json = {**device.metadata_json, "health": health}
    # An unfinished passage still reaches the security officer, as a timed-out recognition failure.
    for passage in db.scalars(select(Passage).where(Passage.status == "processing",
            Passage.received_at < now - timedelta(seconds=settings.passage_timeout_seconds)).with_for_update()):
        passage.status, passage.failure_type, passage.decided_at = "expired", "TIMED_OUT", now
    for cmd in db.scalars(select(GateCommand).where(GateCommand.status.in_(["issued", "delivered", "acknowledged"]), GateCommand.expires_at <= now).with_for_update()):
        cmd.status = "expired"
