"""The access decision for a confidently read confirmed plate, and the plate text rules it relies on.

The worker uses the same plate rules, so the plate it confirms has the key the whitelist is matched on.
"""
import re
from typing import Protocol

class WhitelistEntry(Protocol):
    status: bool
    nama_pemilik: str


# Region letters, a number that does not start with 0, and a suffix that some plates lack (Perpol 7/2021, Pasal 6).
PLATE_GROUPS = re.compile(r"([A-Z]{1,2}) ?([1-9][0-9]{0,3}) ?([A-Z]{0,3})")
# The project's own minimum, stricter than the regulation: it leaves out plates such as B 1.
MIN_PLATE_CHARACTERS = 3


def normalize_plate(value: str) -> str:
    """The plate as it is stored and shown: region, number and suffix separated by single spaces.

    Text that is not a plate only has its whitespace collapsed."""
    text = " ".join(value.upper().split())
    match = PLATE_GROUPS.fullmatch(text)
    return " ".join(filter(None, match.groups())) if match else text


def plate_key(value: str) -> str:
    return "".join(value.upper().split())


def is_valid_plate(value: str) -> bool:
    return bool(PLATE_GROUPS.fullmatch(normalize_plate(value))) and len(plate_key(value)) >= MIN_PLATE_CHARACTERS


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
