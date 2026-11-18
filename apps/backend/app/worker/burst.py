"""Two-frame plate confirmation for one tracked vehicle."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from app.services.inference.decision import is_valid_plate, normalize_plate, plate_key

if TYPE_CHECKING:
    from app.worker.adapters import InferenceOutput

# Starting values for usable plate crops; they still need validation on real camera samples.
MIN_PLATE_WIDTH = 24
MIN_PLATE_HEIGHT = 8
MIN_SHARPNESS = 1.0
CONFIRMATIONS_REQUIRED = 2


@dataclass(frozen=True)
class Candidate:
    timestamp: datetime
    observation: InferenceOutput

    @property
    def plate(self) -> str:
        return normalize_plate(self.observation["plate"])

    @property
    def key(self) -> str:
        return plate_key(self.observation["plate"])


def usable_candidates(candidates):
    usable = [c for c in candidates
              if is_valid_plate(c.plate)
              and c.observation["plate_width"] >= MIN_PLATE_WIDTH
              and c.observation["plate_height"] >= MIN_PLATE_HEIGHT
              and c.observation["sharpness"] >= MIN_SHARPNESS
              and not c.observation["crop_clipped"]]
    # Re-reading the same capture cannot provide another confirmation.
    distinct = {}
    for candidate in usable:
        distinct.setdefault(candidate.timestamp, candidate)
    return list(distinct.values())


def choose_candidate(candidates):
    usable = usable_candidates(candidates)
    if not usable:
        return None, "no_acceptable_candidate"
    counts = Counter(c.key for c in usable)
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None, "ambiguous_plate"
    key = ranked[0][0]
    matching = [c for c in usable if c.key == key]
    if len(matching) < CONFIRMATIONS_REQUIRED:
        return None, "insufficient_confirmation"
    sharpest = max(c.observation["sharpness"] for c in matching)
    # Exclude clearly softer images, then preserve the strongest OCR observation.
    clear = [c for c in matching if c.observation["sharpness"] >= sharpest / 2]
    winner = max(clear, key=lambda c: (c.observation["confidence_ocr"],
                                       c.observation["confidence_detection"],
                                       c.observation["sharpness"]))
    return winner, None
