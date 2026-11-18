"""Camera-local vehicle identity, directional crossing, and OCR consensus.

Geometry is normalized to frame size. The worker passes one detector result per
frame and an observer that reads a plate only from the matched vehicle box.
This module never decides whitelist access or talks to a controller.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from math import hypot
from typing import Callable
from uuid import uuid4

from app.worker.burst import Candidate, choose_candidate


@dataclass(frozen=True)
class VehicleDetection:
    bbox: tuple[float, float, float, float]
    class_name: str
    confidence: float


@dataclass
class Track:
    id: int
    event_id: str
    bbox: tuple[float, float, float, float]
    class_name: str
    first_seen: datetime
    hits: int = 1
    missed: int = 0
    previous_side: float | None = None
    last_ocr: datetime | None = None
    candidates: list[Candidate] = field(default_factory=list)
    emitted: bool = False
    evidence: bytes | None = None
    failure_type: str | None = None
    previous_center: tuple[float, float] | None = None


@dataclass(frozen=True)
class FinalizedVehicle:
    event_id: str
    track_id: int
    class_name: str
    crossed_at: datetime
    response_ms: int
    winner: Candidate | None
    issue: str | None
    readings: tuple[Candidate, ...] = ()
    evidence: bytes | None = None


def intersection_over_union(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0, x2 - x1) * max(0, y2 - y1)
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - overlap
    return overlap / union if union else 0.0


class VehicleFlow:
    def __init__(self, line, direction="positive_to_negative", *, iou_threshold=.3,
                 min_hits=2, max_missed=10, line_margin=.005,
                 ocr_interval_seconds=.2, candidate_window_seconds=.8):
        (x1, y1), (x2, y2) = line
        if any(not 0 <= value <= 1 for value in (x1, y1, x2, y2)):
            raise ValueError("Crossing line coordinates must be normalized to 0..1")
        self.line_length = hypot(x2 - x1, y2 - y1)
        if self.line_length == 0:
            raise ValueError("Crossing line endpoints must differ")
        if direction not in ("positive_to_negative", "negative_to_positive"):
            raise ValueError("Unsupported crossing direction")
        self.line = line
        self.direction = direction
        self.iou_threshold = iou_threshold
        self.min_hits = min_hits
        self.max_missed = max_missed
        self.line_margin = line_margin
        self.ocr_interval = timedelta(seconds=ocr_interval_seconds)
        self.candidate_window = timedelta(seconds=candidate_window_seconds)
        self.tracks: dict[int, Track] = {}
        self.next_track_id = 1

    def _side(self, bbox, frame_size):
        width, height = frame_size
        if width <= 0 or height <= 0:
            raise ValueError("Frame dimensions must be positive")
        center_x = (bbox[0] + bbox[2]) / (2 * width)
        center_y = (bbox[1] + bbox[3]) / (2 * height)
        (x1, y1), (x2, y2) = self.line
        return ((x2 - x1) * (center_y - y1) -
                (y2 - y1) * (center_x - x1)) / self.line_length

    def _assign(self, timestamp, detections):
        matches = []
        pairs = sorted(
            ((intersection_over_union(track.bbox, detection.bbox), track_id, index)
             for track_id, track in self.tracks.items()
             for index, detection in enumerate(detections)
             if track.class_name == detection.class_name),
            reverse=True,
        )
        used_tracks, used_detections = set(), set()
        for score, track_id, index in pairs:
            if score < self.iou_threshold:
                break
            if track_id in used_tracks or index in used_detections:
                continue
            used_tracks.add(track_id)
            used_detections.add(index)
            track = self.tracks[track_id]
            track.bbox = detections[index].bbox
            track.hits += 1
            track.missed = 0
            matches.append((track, detections[index]))

        for track_id, track in list(self.tracks.items()):
            if track_id not in used_tracks:
                track.missed += 1
                if track.missed > self.max_missed:
                    del self.tracks[track_id]
        for index, detection in enumerate(detections):
            if index in used_detections:
                continue
            track = Track(self.next_track_id, str(uuid4()), detection.bbox,
                          detection.class_name, timestamp)
            self.tracks[track.id] = track
            self.next_track_id += 1
            matches.append((track, detection))
        return matches

    def process_frame(self, timestamp: datetime, frame_size: tuple[int, int],
                      detections: list[VehicleDetection],
                      observe: Callable[[VehicleDetection], dict]):
        """Return finalized crossings; observe is called for each active track box."""
        outcomes = []
        for track, detection in self._assign(timestamp, detections):
            if track.emitted:
                continue
            side = self._side(detection.bbox, frame_size)
            previous = track.previous_side
            previous_center = track.previous_center
            center = ((detection.bbox[0] + detection.bbox[2]) / (2 * frame_size[0]),
                      (detection.bbox[1] + detection.bbox[3]) / (2 * frame_size[1]))
            if abs(side) >= self.line_margin:
                track.previous_side = side
                track.previous_center = center
            should_cross = (track.hits >= self.min_hits and previous is not None and
                            abs(side) >= self.line_margin and
                            ((previous > 0 > side and self.direction == "positive_to_negative") or
                             (previous < 0 < side and self.direction == "negative_to_positive")))
            if should_cross and previous_center:
                ratio = previous / (previous - side)
                point = tuple(a + ratio * (b - a) for a, b in zip(previous_center, center))
                (x1, y1), (x2, y2) = self.line
                projection = ((point[0] - x1) * (x2 - x1) + (point[1] - y1) * (y2 - y1)) / self.line_length**2
                should_cross = 0 <= projection <= 1

            if track.last_ocr is None or timestamp - track.last_ocr >= self.ocr_interval:
                observation = observe(detection)
                track.last_ocr = timestamp
                if observation and observation.get("image"):
                    track.evidence = observation["image"]
                if observation and "failure_type" not in observation:
                    track.candidates.append(Candidate(timestamp, observation))
                elif observation:
                    track.failure_type = observation["failure_type"]
            track.candidates = [candidate for candidate in track.candidates
                                if timedelta(0) <= timestamp - candidate.timestamp <= self.candidate_window][-6:]
            if not should_cross:
                continue
            winner, issue = choose_candidate(track.candidates)
            if not track.candidates and track.failure_type:
                issue = track.failure_type
            track.emitted = True
            outcomes.append(FinalizedVehicle(
                event_id=track.event_id, track_id=track.id, class_name=track.class_name,
                crossed_at=timestamp,
                response_ms=max(0, round((timestamp - (winner.timestamp if winner else timestamp)).total_seconds() * 1000)),
                winner=winner, issue=issue, readings=tuple(track.candidates),
                evidence=winner.observation["image"] if winner else track.evidence,
            ))
        return outcomes
