import threading
import time
from datetime import timedelta
from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from app.core.auth import current_user, inference_worker, controller, device_auth
from app.core.config import settings
from app.core.http import fail, iso, row_dict
from app.db.models import Camera, Device, GateCommand, Passage, Snapshot, utcnow
from app.db.session import get_db
from app.schemas.requests import Ack, Heartbeat
from app.services.dashboard import camera_source, monitor_view, recognition_failures

router = APIRouter()

# The latest annotated camera frame of each camera, kept in memory only: the live view is for watching,
# not evidence, so it is never stored. The API runs as one process, so every request sees the same frames.
live_frames: dict[str, tuple[float, bytes]] = {}
live_frames_lock = threading.Lock()
# A frame older than this means the worker has stopped sending; the dashboard then says the live view is off.
LIVE_FRAME_MAX_AGE_SECONDS = 3

@router.get("/monitor/current", tags=["Dashboard"], summary="The current passage and device health")
def monitor(user=Depends(current_user), db=Depends(get_db)):
    """The newest passage, the last passage with an access decision, and the health of the worker and gate.

    The dashboard polls this every 500 ms while it is visible."""
    return monitor_view(db)

@router.get("/worker/config", tags=["Worker passages"], summary="Read the camera, its source and approach line")
def worker_config(device=Depends(inference_worker), db=Depends(get_db)):
    """The worker's camera, the camera source chosen for it and each camera source's approach line.

    The worker reads this every 2 s, so a camera source chosen with `app.cli camera-source` takes effect without a restart."""
    camera = db.get(Camera, device.camera_id)
    clip = camera.config.get("crossing")
    # Until the NVR's or the webcam's view has an approach line of its own it uses the clip's, so switching
    # never stops the worker; the line drawn on the live view shows whether it fits that view.
    crossings = {"clip": clip, "nvr": camera.config.get("nvr_crossing") or clip,
                 "webcam": camera.config.get("webcam_crossing") or clip}
    return {"camera_id": camera.id, "camera_source": camera_source(camera), "crossings": crossings}

@router.put("/worker/live-frame", status_code=204, tags=["Worker passages"],
            summary="Replace the camera's live frame",
            openapi_extra={"requestBody": {"required": True, "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}}})
async def put_live_frame(request: Request, device=Depends(inference_worker)):
    """Replace the worker camera's live frame: the frame it last processed, with the approach line and detections drawn on it."""
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 2 * 1024 * 1024:
            fail(413, "VALIDATION_ERROR", "Image exceeds 2 MiB")
    # Served back as image/jpeg, so only a JPEG is accepted.
    if not data.startswith(b"\xff\xd8"):
        fail(400, "VALIDATION_ERROR", "Live frame must be a JPEG image")
    with live_frames_lock:
        live_frames[device.camera_id] = (time.monotonic(), bytes(data))


@router.get("/cameras/{camera_id}/live-frame", tags=["Dashboard"], summary="The camera's live frame",
            responses={200: {"content": {"image/jpeg": {}}}})
def get_live_frame(camera_id: str, user=Depends(current_user)):
    """The camera's latest annotated frame; 404 when the worker has not sent one in the last 3 s."""
    with live_frames_lock:
        received, image = live_frames.get(camera_id, (0, b""))
    if not image or time.monotonic() - received > LIVE_FRAME_MAX_AGE_SECONDS:
        fail(404, "NOT_FOUND", "No live frame")
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

@router.get("/recognition-failures", tags=["Dashboard"], summary="Recent recognition failures")
def failures(user=Depends(current_user), db=Depends(get_db)):
    """The newest 100 passages that need manual handling, newest first."""
    return recognition_failures(db)

@router.post("/passages/{passage_id}/displayed", status_code=204, tags=["Dashboard"],
             summary="Mark a passage's access decision as displayed")
def displayed(passage_id: int, user=Depends(current_user), db=Depends(get_db)):
    """Record when the dashboard first showed the passage's access decision; passage latency ends here (ADR 0001).

    The first display wins, so another browser or a later refresh does not move it."""
    passage = db.scalar(select(Passage).where(Passage.id == passage_id, Passage.status == "decided").with_for_update())
    if not passage:
        fail(404, "NOT_FOUND", "Passage not found")
    if passage.displayed_at is None:
        passage.displayed_at = utcnow()
        db.commit()

@router.post("/devices/{device_id}/heartbeat", tags=["Devices"])
def heartbeat(device_id: str, payload: Heartbeat | None = None, device=Depends(device_auth), db=Depends(get_db)):
    """Report that the worker or gate controller is alive; the worker also reports whether its models are ready."""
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

@router.get("/snapshots/{snapshot_id}", tags=["Dashboard"])
def snapshot(snapshot_id: str, user=Depends(current_user), db=Depends(get_db)):
    snap = db.get(Snapshot, snapshot_id)
    if not snap:
        fail(404, "NOT_FOUND", "Snapshot not found")
    root = settings.snapshot_storage_path.resolve()
    path = (root / snap.filename).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        fail(404, "NOT_FOUND", "Snapshot unavailable")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

@router.get("/gate-commands", tags=["Dashboard"], summary="Recent gate commands")
def commands(user=Depends(current_user), db=Depends(get_db)):
    return [row_dict(c) for c in db.scalars(select(GateCommand).order_by(GateCommand.issued_at.desc()).limit(100))]

@router.get("/gate-commands/pending", tags=["Gate controller"], summary="Fetch pending gate commands")
def pending(device=Depends(controller), db=Depends(get_db)):
    """Fetch this gate's open gate commands; each references the accepted passage it was issued for."""
    rows = db.scalars(select(GateCommand).where(GateCommand.gate_id == device.gate_id,
        GateCommand.status.in_(["issued", "delivered"]), GateCommand.expires_at > utcnow(),
        (GateCommand.controller_id.is_(None)) | (GateCommand.controller_id == device.id)).order_by(GateCommand.passage_id).limit(20).with_for_update()).all()
    for row in rows:
        if row.status == "issued":
            row.status, row.controller_id, row.delivered_at = "delivered", device.id, utcnow()
    db.commit()
    return [row_dict(row) for row in rows]

@router.get("/gate-decisions/latest", tags=["Gate controller"], summary="This gate's latest passage outcome")
def latest_decision(device=Depends(controller), db=Depends(get_db)):
    """The last passage at this gate to get an access decision or become a recognition failure, for the gate's
    LCD; null before the first. Only the latest is kept: the LCD shows one outcome at a time."""
    passage = db.scalar(select(Passage).join(Device, Device.id == Passage.device_id)
        .where(Device.gate_id == device.gate_id, Passage.decided_at.is_not(None))
        .order_by(Passage.decided_at.desc(), Passage.id.desc()).limit(1))
    if passage is None:
        return None
    return {"passage_id": passage.id, "plate": passage.plate, "decision": passage.decision,
            "failure_type": passage.failure_type}

@router.post("/gate-commands/{command_id}/ack", tags=["Gate controller"], summary="Acknowledge or report a gate command")
def acknowledge(command_id: str, payload: Ack, device=Depends(controller), db=Depends(get_db)):
    row = db.scalar(select(GateCommand).where(GateCommand.id == command_id).with_for_update())
    if not row:
        fail(404, "NOT_FOUND", "Command not found")
    if row.gate_id != device.gate_id or row.controller_id != device.id:
        fail(403, "FORBIDDEN", "Command belongs to another controller")
    if row.status == payload.status:
        return row_dict(row)
    if row.expires_at <= utcnow() or row.status in ("expired", "executed", "failed"):
        fail(409, "COMMAND_CLOSED", "Command expired or already completed")
    if payload.status == "waiting":
        if row.status != "delivered":
            fail(409, "CONFLICT", "Invalid command transition")
        # The vehicle is queued behind one the gate is open for. Each poll renews the command for one more
        # TTL, so it still expires soon after a controller stops asking for it.
        row.expires_at = utcnow() + timedelta(seconds=settings.gate_command_ttl_seconds)
        db.commit()
        return row_dict(row)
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
    return row_dict(row)
