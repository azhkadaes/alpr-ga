from sqlalchemy import select
from collections import Counter
from app.core.config import settings
from app.db.models import Detection, Device, Failure, GateCommand, Inference, utcnow
from app.services.events import iso, result


def device_health(device):
    connected = (device.active and device.last_heartbeat is not None
                 and (utcnow() - device.last_heartbeat).total_seconds() <= settings.worker_stale_after_seconds)
    return {"device_id": device.id, "camera_id": device.camera_id, "kind": device.kind,
            "last_heartbeat": iso(device.last_heartbeat),
            "status": "online" if connected else "disconnected",
            "runtime": device.metadata_json.get("runtime"),
            "runtime_reported_at": device.metadata_json.get("runtime_reported_at")}


def current_monitor(db):
    detection = db.scalar(select(Detection).order_by(Detection.id.desc()).limit(1))
    latest = db.scalar(select(Inference).order_by(Inference.id.desc()).limit(1))
    passage = None
    if detection:
        inference = db.scalar(select(Inference).where(Inference.detection_id == detection.id))
        failure = db.scalar(select(Failure).where(Failure.detection_id == detection.id))
        command = db.scalar(select(GateCommand).where(GateCommand.inference_id == inference.id)) if inference else None
        context = detection.recognition_context
        counts = Counter("".join(r["plate"].upper().split()) for r in context.get("readings", [])) if context else None
        passage = {"id": detection.id, "camera_id": detection.camera_id,
                   "status": detection.status, "started_at": iso(detection.started_at),
                   "inference_id": inference.id if inference else None,
                   "failure_type": failure.failure_type if failure else None,
                   "ocr_status": failure.ocr_status if failure else None,
                   "snapshot_url": f"/api/v1/snapshots/{detection.snapshot_id}" if detection.snapshot_id else None,
                   "recognition_context": context,
                   "confirmation_count": max(counts.values(), default=0) if counts is not None else None,
                   "command_status": command.status if command else None}
    return {"checked_at": iso(utcnow()), "current_passage": passage,
            "last_result": result(db, latest) if latest else None,
            "devices": [device_health(d) for d in db.scalars(select(Device).order_by(Device.id))]}
