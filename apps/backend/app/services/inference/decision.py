import re
from typing import Protocol
from app.core.config import settings

class PlateObservation(Protocol):
    plate: str
    confidence_ocr: float

class WhitelistMatch(Protocol):
    status: bool
    nama_pemilik: str


def normalize_plate(value: str) -> str:
    return " ".join(value.strip().upper().split())


def plate_key(value: str) -> str:
    return normalize_plate(value).replace(" ", "")


def is_valid_plate(value: str) -> bool:
    return bool(re.fullmatch(settings.plate_pattern, normalize_plate(value)))


def evaluate_inference(event: PlateObservation, whitelist: dict[str, WhitelistMatch]):
    match = whitelist.get(plate_key(event.plate))
    if event.confidence_ocr < settings.ocr_confidence_threshold:
        reason = "LOW_CONFIDENCE"
    elif match is None:
        reason = "PLATE_NOT_REGISTERED"
    elif not match.status:
        reason = "ENTRY_DISABLED"
    else:
        reason = "WHITELIST_MATCH"
    return {"decision": "Diterima" if reason == "WHITELIST_MATCH" else "Ditolak",
            "reason": reason, "whitelist_verified": match is not None,
            "owner_name": match.nama_pemilik if match else None}
