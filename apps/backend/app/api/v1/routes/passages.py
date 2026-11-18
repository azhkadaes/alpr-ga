import hashlib
import io
from uuid import uuid4
from fastapi import APIRouter, Depends, Request
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from app.core.auth import worker
from app.core.config import settings
from app.core.http import fail
from app.db.models import Passage, Snapshot
from app.db.session import get_db
from app.schemas.requests import ConfirmedPlate, PassageStart, RecognitionFailure
from app.services.passages import record_confirmed_plate, record_recognition_failure, start_passage

router = APIRouter(tags=["Worker passages"])


@router.post("/passages", status_code=201, summary="Start a passage")
def start(payload: PassageStart, device=Depends(worker), db=Depends(get_db)):
    """Start a passage when a vehicle crosses the approach line.

    Republishing the same client passage id returns the same passage."""
    data = start_passage(db, device, payload)
    db.commit()
    return data


@router.post("/passages/{passage_id}/snapshot", status_code=201, summary="Upload a passage's snapshot",
             openapi_extra={"requestBody": {"required": True, "content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}}})
async def upload_snapshot(passage_id: int, request: Request, device=Depends(worker), db=Depends(get_db)):
    """Upload the passage's snapshot as the raw JPEG request body, before closing the passage."""
    passage = db.scalar(select(Passage).where(Passage.id == passage_id,
        Passage.device_id == device.id).with_for_update())
    if not passage:
        fail(404, "NOT_FOUND", "Passage not found for this device", "passage_id")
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
    if passage.snapshot_id:
        current = db.get(Snapshot, passage.snapshot_id)
        if current and current.sha256 == checksum:
            return {"snapshot_id": current.id, "snapshot_url": f"/api/v1/snapshots/{current.id}"}
        fail(409, "CONFLICT", "Passage already has a different snapshot", "passage_id")
    if passage.status != "processing":
        fail(409, "PASSAGE_CLOSED", "Passage is already closed", "passage_id")
    identifier = str(uuid4())
    root = settings.snapshot_storage_path.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / (identifier + ".jpg")
    path.write_bytes(content)
    db.add(Snapshot(id=identifier, filename=path.name, sha256=checksum))
    try:
        # Insert the referenced snapshot before updating the passage's foreign key.
        db.flush()
        passage.snapshot_id = identifier
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    return {"snapshot_id": identifier, "snapshot_url": f"/api/v1/snapshots/{identifier}"}


@router.post("/passages/{passage_id}/confirmed-plate", summary="Send the confirmed plate")
def send_confirmed_plate(passage_id: int, payload: ConfirmedPlate, device=Depends(worker), db=Depends(get_db)):
    """Close the passage with its confirmed plate; the API makes the access decision.

    A plate read below the OCR confidence threshold gets no access decision: the passage becomes a
    recognition failure (LOW_CONFIDENCE) for the security officer. An accepted passage gets a gate
    command. Republishing the same plate returns the same outcome."""
    data = record_confirmed_plate(db, device, passage_id, payload)
    db.commit()
    return data


@router.post("/passages/{passage_id}/recognition-failure", summary="Send a recognition failure")
def send_recognition_failure(passage_id: int, payload: RecognitionFailure, device=Depends(worker), db=Depends(get_db)):
    """Close the passage as a recognition failure when no plate was confirmed; it needs manual handling."""
    data = record_recognition_failure(db, device, passage_id, payload)
    db.commit()
    return data
