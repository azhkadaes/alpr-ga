"""The access decision for a confidently read confirmed plate, and the plate text rules it relies on.

The worker uses the same plate rules, so the plate it confirms has the key the whitelist is matched on.
"""
import re
from typing import Protocol
from app.core.config import settings

class WhitelistEntry(Protocol):
    status: bool
    nama_pemilik: str


PLATE_GROUPS = re.compile(r"([A-Z]{1,2}) ?(\d{1,4}) ?([A-Z]{0,3})")


def normalize_plate(value: str) -> str:
    """The plate as it is stored and shown: region, number and suffix separated by single spaces.

    Text that is not a plate only has its whitespace collapsed."""
    text = " ".join(value.upper().split())
    match = PLATE_GROUPS.fullmatch(text)
    return " ".join(filter(None, match.groups())) if match else text


def plate_key(value: str) -> str:
    return "".join(value.upper().split())


def is_valid_plate(value: str) -> bool:
    return bool(re.fullmatch(settings.plate_pattern, normalize_plate(value)))


def decide_access(entry: WhitelistEntry | None):
    """The access decision for a confidently read confirmed plate, given the whitelist entry with its plate key, if any."""
    if entry is None:
        reason = "PLATE_NOT_REGISTERED"
    elif not entry.status:
        reason = "ENTRY_DISABLED"
    else:
        reason = "WHITELIST_MATCH"
    return {"decision": "Diterima" if reason == "WHITELIST_MATCH" else "Ditolak",
            "reason": reason, "owner_name": entry.nama_pemilik if entry else None}
