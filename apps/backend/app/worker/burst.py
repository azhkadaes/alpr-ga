"""Bounded frame sampling and selection for one visible plate at a time."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from app.services.inference.decision import is_valid_plate, normalize_plate, plate_key

if TYPE_CHECKING:
    from app.worker.adapters import InferenceOutput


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


def collect_frames(first, capture, count=6, window_ms=1000, sample_interval=.1):
    """Keep only fresh, distinct frames from the capture thread during one burst."""
    frames = [first]
    if capture is None or count <= 1:
        return frames
    deadline = time.monotonic() + window_ms / 1000
    spacing = max(sample_interval, window_ms / 1000 / (count - 1))
    next_sample = time.monotonic() + spacing
    last_timestamp = first[0]
    while len(frames) < count and time.monotonic() < deadline:
        if time.monotonic() < next_sample:
            time.sleep(min(.01, next_sample - time.monotonic()))
            continue
        item = capture.take()
        if item is None:
            time.sleep(.01)
            continue
        timestamp, _ = item
        if timestamp <= last_timestamp or (datetime.now(timezone.utc) - timestamp).total_seconds() > 1:
            continue
        frames.append(item)
        last_timestamp = timestamp
        next_sample = time.monotonic() + spacing
    return frames


def spaced_frames(frames, limit=3):
    """Bound expensive OCR work while retaining the beginning and end of a burst."""
    if limit <= 0:
        return []
    if limit == 1:
        return frames[:1]
    if len(frames) <= limit:
        return frames
    return [frames[round(i * (len(frames) - 1) / (limit - 1))] for i in range(limit)]


def usable_candidates(candidates, min_width=24, min_height=8, min_sharpness=1.0):
    usable = [c for c in candidates
              if is_valid_plate(c.plate)
              and c.observation["plate_width"] >= min_width
              and c.observation["plate_height"] >= min_height
              and c.observation["sharpness"] >= min_sharpness
              and not c.observation["crop_clipped"]]
    # Re-reading the same capture cannot provide another confirmation.
    distinct = {}
    for candidate in usable:
        distinct.setdefault(candidate.timestamp, candidate)
    return list(distinct.values())


def choose_candidate(candidates, min_width=24, min_height=8, min_sharpness=1.0, min_matches=2):
    usable = usable_candidates(candidates, min_width, min_height, min_sharpness)
    if not usable:
        return None, "no_acceptable_candidate"
    counts = Counter(c.key for c in usable)
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None, "ambiguous_plate"
    key = ranked[0][0]
    matching = [c for c in usable if c.key == key]
    if len(matching) < min_matches:
        return None, "insufficient_confirmation"
    sharpest = max(c.observation["sharpness"] for c in matching)
    # Exclude clearly softer images, then preserve the strongest OCR observation.
    clear = [c for c in matching if c.observation["sharpness"] >= sharpest / 2]
    winner = max(clear, key=lambda c: (c.observation["confidence_ocr"],
                                       c.observation["confidence_detection"],
                                       c.observation["sharpness"]))
    return winner, None
