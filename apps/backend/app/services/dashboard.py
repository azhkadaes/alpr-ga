"""What the dashboard reads: the monitor, recognition failures and the access log, all as passages."""
from collections import Counter
from sqlalchemy import func, literal_column, select
from app.core.config import settings
from app.core.http import iso
from app.db.models import Camera, Device, GateCommand, Passage, utcnow

# Passage latency (ADR 0001) in SQL, for sorting the access log and averaging a day's passages.
PASSAGE_LATENCY_MS = func.timestampdiff(literal_column("MICROSECOND"), Passage.crossed_at, Passage.displayed_at) / 1000


def snapshot_url(passage):
    return f"/api/v1/snapshots/{passage.snapshot_id}" if passage.snapshot_id else None


def milliseconds(start, end):
    return max(0, round((end - start).total_seconds() * 1000))


def passage_view(passage, gate_command_status=None):
    """One passage as the dashboard shows it, whether it is processing, decided or a recognition failure."""
    context = passage.recognition_context
    # How many of the passage's plate readings agree with its most common reading.
    agreeing = Counter("".join(r["plate"].upper().split()) for r in context["readings"]) if context else None
    return {"id": passage.id, "camera_id": passage.camera_id, "status": passage.status,
            "crossed_at": iso(passage.crossed_at), "snapshot_url": snapshot_url(passage),
            "confirmed_plate": passage.plate, "confidence_ocr": passage.confidence_ocr,
            "confidence_detection": passage.confidence_detection,
            "access_decision": passage.decision, "reason": passage.reason, "owner_name": passage.owner_name,
            "failure_type": passage.failure_type,
            "unconfirmed_reason": context.get("unconfirmed_reason") if context else None,
            "source": context.get("source") if context else None,
            "confirmation_count": max(agreeing.values(), default=0) if agreeing is not None else None,
            "gate_command_status": gate_command_status,
            # Passage latency (ADR 0001): from the line-crossing frame to the dashboard showing the access decision.
            "passage_latency_ms": milliseconds(passage.crossed_at, passage.displayed_at) if passage.displayed_at else None}


def camera_source(camera):
    """The camera source chosen with app.cli camera-source; a camera nobody has switched reads the gate clip."""
    return camera.config.get("camera_source", "clip")


def device_health(device, camera):
    connected = (device.active and device.last_heartbeat is not None
                 and (utcnow() - device.last_heartbeat).total_seconds() <= settings.worker_stale_after_seconds)
    return {"device_id": device.id, "camera_id": device.camera_id, "kind": device.kind,
            "last_heartbeat": iso(device.last_heartbeat),
            "status": "online" if connected else "disconnected",
            "runtime": device.metadata_json.get("runtime"),
            "runtime_reported_at": device.metadata_json.get("runtime_reported_at"),
            # The camera source chosen for the camera; the runtime says which one the worker reads now.
            "camera_source": camera_source(camera) if camera else None}


def monitor_view(db):
    def view(passage):
        if passage is None:
            return None
        return passage_view(passage, db.scalar(select(GateCommand.status).where(GateCommand.passage_id == passage.id)))

    cameras = {camera.id: camera for camera in db.scalars(select(Camera))}
    current = db.scalar(select(Passage).order_by(Passage.id.desc()).limit(1))
    # The newest passage may be a recognition failure; the last access decision is shown separately as history.
    decided = db.scalar(select(Passage).where(Passage.status == "decided").order_by(Passage.id.desc()).limit(1))
    return {"checked_at": iso(utcnow()), "current_passage": view(current),
            "last_decided_passage": view(decided),
            "devices": [device_health(d, cameras.get(d.camera_id)) for d in db.scalars(select(Device).order_by(Device.id))]}


def recognition_failures(db):
    rows = db.scalars(select(Passage).where(Passage.failure_type.is_not(None)).order_by(Passage.id.desc()).limit(100))
    return [passage_view(row) for row in rows]
