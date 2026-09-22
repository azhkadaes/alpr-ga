import re

PLATE_PATTERN = re.compile(r"^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$")


def normalize_plate(value: str) -> str:
    return " ".join(value.strip().upper().split())


def is_valid_plate(value: str) -> bool:
    return bool(PLATE_PATTERN.fullmatch(normalize_plate(value)))


def evaluate_inference(plate: str, confidence_ocr: float, whitelist: dict[str, object] | None = None) -> tuple[str, str, str]:
    normalized = normalize_plate(plate)

    if confidence_ocr < 0.70:
        return normalized, "Ditolak", "LOW_CONFIDENCE"

    if whitelist is None or normalized not in whitelist:
        return normalized, "Ditolak", "PLATE_NOT_REGISTERED"

    entry = whitelist[normalized]
    if getattr(entry, "status", True) is False:
        return normalized, "Ditolak", "ENTRY_DISABLED"

    return normalized, "Diterima", "WHITELIST_MATCH"
