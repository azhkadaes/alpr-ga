"""Select a plate reading without concatenating unrelated OCR lines."""

from dataclasses import dataclass
import re
from app.services.access_decision import is_valid_plate, normalize_plate, plate_key


# OCR often reads a region letter as the digit it resembles (on the stand-in clip, B as 8 in most
# frames of one car). A plate always starts with its region letters, so a separate leading group
# of these digits in front of the number is read as the letters they resemble.
REGION_LOOKALIKES = {"8": "B", "0": "D", "5": "S", "2": "Z", "6": "G"}


def with_region_letters(value):
    region, _, rest = value.partition(" ")
    if rest[:1].isdigit() and len(region) <= 2 and all(c.isalpha() or c in REGION_LOOKALIKES for c in region):
        return "".join(REGION_LOOKALIKES.get(c, c) for c in region) + " " + rest
    return value


@dataclass(frozen=True)
class PlateText:
    plate: str
    confidence: float
    raw_text: str


def select_plate_text(texts, scores):
    tokens = [(str(text).strip(), float(score)) for text, score in zip(texts, scores)][:12]
    candidates = []
    for start in range(len(tokens)):
        chunks, confidence = [], 1.0
        for end in range(start, min(start + 3, len(tokens))):
            text, score = tokens[end]
            if re.fullmatch(r"\d{1,2}[./-]\d{2,4}", text):
                break
            chunks.append(re.sub(r"[^A-Z0-9 ]", "", text.upper()))
            confidence = min(confidence, score)
            value = with_region_letters(normalize_plate(" ".join(chunks)))
            if is_valid_plate(value):
                candidates.append((start, end, value, confidence))
    # A suffix recognized separately extends its containing plate candidate.
    candidates = [c for c in candidates if not any(
        other[0] <= c[0] and c[1] <= other[1] and (other[0], other[1]) != (c[0], c[1])
        for other in candidates)]
    if len({plate_key(c[2]) for c in candidates}) != 1:
        return None
    selected = max(candidates, key=lambda c: c[3])
    return PlateText(selected[2], selected[3], " | ".join(t[0] for t in tokens)[:64])
