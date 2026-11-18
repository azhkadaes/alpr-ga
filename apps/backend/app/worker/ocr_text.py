"""Select a plate reading without concatenating unrelated OCR lines."""

from dataclasses import dataclass
import re
from app.services.inference.decision import is_valid_plate, normalize_plate, plate_key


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
            value = normalize_plate(" ".join(chunks))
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
