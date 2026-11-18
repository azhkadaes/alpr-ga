"""What the dashboard reads, built from passages.

The response shapes here are the dashboard's existing ones (event, log, failure,
current passage); the dashboard renames them to passage terms in its own
tickets. Every id the dashboard sees for a passage (event, log, inference and
failure id) is the passage id.
"""
from collections import Counter
from sqlalchemy import func, literal_column, select
from app.core.config import settings
from app.core.http import iso, row_dict
from app.db.models import Device, GateCommand, Passage, utcnow

# The dashboard's status names for a passage; "decided" and "expired" are the passage's own.
STATUS_LABELS = {"decided": "completed", "expired": "timed_out"}

# Milliseconds from the line crossing to the access decision, computed in SQL for sorting and averages.
DECISION_MS = func.timestampdiff(literal_column("MICROSECOND"), Passage.crossed_at, Passage.decided_at) / 1000


def snapshot_url(passage):
    return f"/api/v1/snapshots/{passage.snapshot_id}" if passage.snapshot_id else None


def decision_ms(passage):
    return max(0, round((passage.decided_at - passage.crossed_at).total_seconds() * 1000))


def event_view(passage):
    return {"id": passage.id, "plate": passage.plate, "confidence_ocr": passage.confidence_ocr,
            "confidence_detection": passage.confidence_detection, "timestamp": iso(passage.crossed_at),
            "response_ms": decision_ms(passage), "camera_id": passage.camera_id,
            "snapshot_url": snapshot_url(passage) or ""}


def log_view(passage):
    # An owner name is stored exactly when the plate matched a whitelist entry.
    return {**event_view(passage), "inference_id": passage.id,
            "whitelist_verified": passage.owner_name is not None, "owner_name": passage.owner_name,
            "decision": passage.decision, "reason": passage.reason}


def result_view(passage):
    return {"event": event_view(passage), "log": log_view(passage), "gate_open": passage.decision == "Diterima"}


def failure_view(passage):
    return {"id": passage.id, "detection_id": passage.id, "camera_id": passage.camera_id,
            "failure_type": passage.failure_type, "ocr_status": unconfirmed_reason(passage),
            "timestamp": iso(passage.decided_at), "response_ms": decision_ms(passage),
            "manual_verification_required": True, "snapshot_url": snapshot_url(passage)}


def gate_command_view(command):
    return {**row_dict(command), "inference_id": command.passage_id}


def unconfirmed_reason(passage):
    return (passage.recognition_context or {}).get("unconfirmed_reason")


def device_health(device):
    connected = (device.active and device.last_heartbeat is not None
                 and (utcnow() - device.last_heartbeat).total_seconds() <= settings.worker_stale_after_seconds)
    return {"device_id": device.id, "camera_id": device.camera_id, "kind": device.kind,
            "last_heartbeat": iso(device.last_heartbeat),
            "status": "online" if connected else "disconnected",
            "runtime": device.metadata_json.get("runtime"),
            "runtime_reported_at": device.metadata_json.get("runtime_reported_at")}


def current_passage_view(db, passage):
    command = db.scalar(select(GateCommand).where(GateCommand.passage_id == passage.id))
    context = passage.recognition_context
    counts = Counter("".join(r["plate"].upper().split()) for r in context.get("readings", [])) if context else None
    return {"id": passage.id, "camera_id": passage.camera_id,
            "status": STATUS_LABELS.get(passage.status, passage.status), "started_at": iso(passage.crossed_at),
            "inference_id": passage.id if passage.status == "decided" else None,
            "failure_type": passage.failure_type, "ocr_status": unconfirmed_reason(passage),
            "snapshot_url": snapshot_url(passage), "recognition_context": context,
            "confirmation_count": max(counts.values(), default=0) if counts is not None else None,
            "command_status": command.status if command else None}


def current_monitor(db):
    current = db.scalar(select(Passage).order_by(Passage.id.desc()).limit(1))
    decided = db.scalar(select(Passage).where(Passage.status == "decided").order_by(Passage.id.desc()).limit(1))
    return {"checked_at": iso(utcnow()),
            "current_passage": current_passage_view(db, current) if current else None,
            "last_result": result_view(decided) if decided else None,
            "devices": [device_health(d) for d in db.scalars(select(Device).order_by(Device.id))]}
