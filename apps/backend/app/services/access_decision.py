"""The access decision for a confirmed plate, and the plate text rules it relies on.

The worker uses the same plate rules, so the plate it confirms has the key the whitelist is matched on.
"""
import re
from typing import Protocol
from app.core.config import settings

class WhitelistEntry(Protocol):
    status: bool
    nama_pemilik: str


def normalize_plate(value: str) -> str:
    return " ".join(value.strip().upper().split())


def plate_key(value: str) -> str:
    return normalize_plate(value).replace(" ", "")


def is_valid_plate(value: str) -> bool:
    return bool(re.fullmatch(settings.plate_pattern, normalize_plate(value)))


def decide_access(confidence_ocr: float, entry: WhitelistEntry | None):
    """The access decision for a confirmed plate, given the whitelist entry with its plate key, if any."""
    if confidence_ocr < settings.ocr_confidence_threshold:
        reason = "LOW_CONFIDENCE"
    elif entry is None:
        reason = "PLATE_NOT_REGISTERED"
    elif not entry.status:
        reason = "ENTRY_DISABLED"
    else:
        reason = "WHITELIST_MATCH"
    return {"decision": "Diterima" if reason == "WHITELIST_MATCH" else "Ditolak",
            "reason": reason, "owner_name": entry.nama_pemilik if entry else None}
