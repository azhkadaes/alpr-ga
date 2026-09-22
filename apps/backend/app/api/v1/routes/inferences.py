from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import require_device_key
from app.schemas.models import InferenceEventIn, InferenceResponse
from app.services.inference.decision import evaluate_inference, is_valid_plate, normalize_plate

router = APIRouter()


@router.post("/inferences", status_code=status.HTTP_201_CREATED)
def create_inference(payload: InferenceEventIn, _: None = Depends(require_device_key)) -> InferenceResponse:
    plate = normalize_plate(payload.plate)
    if not is_valid_plate(plate):
        raise HTTPException(status_code=422, detail={"error": {"code": "INVALID_PLATE_FORMAT", "message": "Format pelat tidak valid", "field": "plate"}})

    _, decision, reason = evaluate_inference(plate, payload.confidence_ocr, {plate: type("Entry", (), {"status": True})()})
    gate_open = decision == "Diterima"
    event = {
        "id": 1,
        "plate": plate,
        "confidence_ocr": payload.confidence_ocr,
        "confidence_detection": payload.confidence_detection,
        "timestamp": payload.timestamp,
        "camera_id": payload.camera_id,
        "snapshot_url": payload.snapshot_url,
        "response_ms": payload.response_ms,
    }
    log = {
        "id": 1,
        "inference_id": 1,
        "plate": plate,
        "confidence_ocr": payload.confidence_ocr,
        "confidence_detection": payload.confidence_detection,
        "whitelist_verified": decision == "Diterima",
        "owner_name": "Demo Owner" if gate_open else None,
        "decision": decision,
        "reason": reason,
        "response_ms": payload.response_ms,
        "timestamp": payload.timestamp,
        "camera_id": payload.camera_id,
        "snapshot_url": payload.snapshot_url,
    }
    return {"event": event, "log": log, "gate_open": gate_open}


@router.get("/inferences/latest")
def get_latest_inference() -> dict | None:
    return None


@router.get("/inferences/stream")
def stream_inferences():
    return {"status": "not_implemented"}
