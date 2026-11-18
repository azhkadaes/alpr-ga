import hashlib
import io
from uuid import uuid4
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from app.core.auth import current_user, worker, controller, device_auth
from app.core.config import settings
from app.core.http import fail
from app.db.models import *
from app.db.session import get_db
from app.schemas.requests import EventInput, FailureInput, Start, Ack, Heartbeat
from app.services.events import ingest, report_failure, start_detection, record, iso, wire_failure
from app.services.monitor import current_monitor

router = APIRouter()

@router.get("/monitor/current")
def monitor(user=Depends(current_user), db=Depends(get_db)):
    return current_monitor(db)

@router.get("/worker/config")
def worker_config(device=Depends(worker), db=Depends(get_db)):
    camera = db.get(Camera, device.camera_id)
    return {"camera_id": camera.id, "crossing": camera.config.get("crossing")}

@router.post("/inferences", status_code=201)
def inference(payload: EventInput, device=Depends(worker), db=Depends(get_db)):
    data = ingest(db, device, payload)
    db.commit()
    return data

@router.post("/detections/start", status_code=201)
def detection_started(payload: Start, device=Depends(worker), db=Depends(get_db)):
    data = start_detection(db, device, payload)
    db.commit()
    return data

@router.post("/inference-failures", status_code=201)
def failure(payload: FailureInput, device=Depends(worker), db=Depends(get_db)):
    data = report_failure(db, device, payload)
    db.commit()
    return data

@router.get("/inference-failures")
def failures(user=Depends(current_user), db=Depends(get_db)):
    return [wire_failure(db, row) for row in db.scalars(select(Failure).order_by(Failure.id.desc()).limit(100))]

@router.post("/inferences/{inference_id}/displayed", status_code=204)
def displayed(inference_id: int, user=Depends(current_user), db=Depends(get_db)):
    log = db.scalar(select(AccessLog).where(AccessLog.inference_id == inference_id).with_for_update())
    if not log:
        fail(404, "NOT_FOUND", "Inference not found")
    if log.displayed_at is None:
        log.displayed_at = utcnow()
        db.commit()

@router.post("/devices/{device_id}/heartbeat")
def heartbeat(device_id: str, payload: Heartbeat | None = None, device=Depends(device_auth), db=Depends(get_db)):
    if device.id != device_id:
        fail(403, "FORBIDDEN", "Cannot update another device")
    row = db.scalar(select(Device).where(Device.id == device.id).with_for_update())
    row.last_heartbeat = utcnow()
    if row.metadata_json.get("health") != "online":
        row.metadata_json = {**row.metadata_json, "health": "online"}
    if payload and payload.runtime:
        if device.kind != "inference_worker":
            fail(403, "FORBIDDEN", "Only inference workers report runtime readiness")
        row.metadata_json = {**row.metadata_json, "runtime": payload.runtime.model_dump(mode="json"),
                             "runtime_reported_at": iso(utcnow())}
    db.commit()
    return {"device_id": device.id, "status": "online"}

@router.post("/detections/{detection_id}/snapshot", status_code=201)
async def upload_snapshot(detection_id: int, request: Request, device=Depends(worker), db=Depends(get_db)):
    detection = db.scalar(select(Detection).where(Detection.id == detection_id,
        Detection.device_id == device.id).with_for_update())
    if not detection:
        fail(404, "NOT_FOUND", "Detection not found for this device", "detection_id")
    if detection.status != "processing":
        fail(409, "EVENT_CLOSED", "Detection is already closed", "detection_id")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 5 * 1024 * 1024:
            fail(413, "VALIDATION_ERROR", "Image exceeds 5 MiB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > 16_000_000:
                fail(400, "VALIDATION_ERROR", "Image dimensions exceed limit")
            clean = io.BytesIO()
            image.convert("RGB").save(clean, format="JPEG", quality=90)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        fail(400, "VALIDATION_ERROR", "Invalid image")
    content = clean.getvalue()
    checksum = hashlib.sha256(content).hexdigest()
    if detection.snapshot_id:
        current = db.get(Snapshot, detection.snapshot_id)
        if current and current.sha256 == checksum:
            return {"snapshot_id": current.id, "snapshot_url": f"/api/v1/snapshots/{current.id}"}
        fail(409, "CONFLICT", "Detection already has a different snapshot", "detection_id")
    identifier = str(uuid4())
    root = settings.snapshot_storage_path.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / (identifier + ".jpg")
    path.write_bytes(content)
    snap = Snapshot(id=identifier, filename=path.name, sha256=checksum)
    db.add(snap)
    try:
        # Insert the referenced snapshot before updating the detection FK.
        db.flush()
        detection.snapshot_id = identifier
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return {"snapshot_id": identifier, "snapshot_url": f"/api/v1/snapshots/{identifier}"}

@router.get("/snapshots/{snapshot_id}")
def snapshot(snapshot_id: str, user=Depends(current_user), db=Depends(get_db)):
    snap = db.get(Snapshot, snapshot_id)
    if not snap:
        fail(404, "NOT_FOUND", "Snapshot not found")
    root = settings.snapshot_storage_path.resolve()
    path = (root / snap.filename).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        fail(404, "NOT_FOUND", "Snapshot unavailable")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

@router.get("/gate-commands")
def commands(user=Depends(current_user), db=Depends(get_db)):
    return [record(c) for c in db.scalars(select(GateCommand).order_by(GateCommand.issued_at.desc()).limit(100))]

@router.get("/gate-commands/pending")
def pending(device=Depends(controller), db=Depends(get_db)):
    rows = db.scalars(select(GateCommand).where(GateCommand.gate_id == device.gate_id,
        GateCommand.status.in_(["issued", "delivered"]), GateCommand.expires_at > utcnow(),
        (GateCommand.controller_id.is_(None)) | (GateCommand.controller_id == device.id)).order_by(GateCommand.issued_at).limit(20).with_for_update()).all()
    for row in rows:
        if row.status == "issued":
            row.status, row.controller_id, row.delivered_at = "delivered", device.id, utcnow()
    db.commit()
    return [record(row) for row in rows]

@router.post("/gate-commands/{command_id}/ack")
def acknowledge(command_id: str, payload: Ack, device=Depends(controller), db=Depends(get_db)):
    row = db.scalar(select(GateCommand).where(GateCommand.id == command_id).with_for_update())
    if not row:
        fail(404, "NOT_FOUND", "Command not found")
    if row.gate_id != device.gate_id or row.controller_id != device.id:
        fail(403, "FORBIDDEN", "Command belongs to another controller")
    if row.status == payload.status:
        return record(row)
    if row.expires_at <= utcnow() or row.status in ("expired", "executed", "failed"):
        fail(409, "COMMAND_CLOSED", "Command expired or already completed")
    allowed = {"delivered": {"acknowledged", "failed"}, "acknowledged": {"executed", "failed"}}
    if payload.status not in allowed.get(row.status, set()):
        fail(409, "CONFLICT", "Invalid command transition")
    row.status = payload.status
    row.controller_response = payload.message
    if payload.status == "acknowledged":
        row.acknowledged_at = utcnow()
    if payload.status == "executed":
        row.executed_at = utcnow()
    db.commit()
    return record(row)
