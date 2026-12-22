"""Camera-local vehicle identity, directional crossing, and OCR consensus.

Geometry is normalized to frame size. The worker passes one detector result per
frame and a reader that reads each plate only from its matched vehicle box.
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
    client_passage_id: str
    bbox: tuple[float, float, float, float]
    class_name: str
    confidence: float
    first_seen: datetime
    hits: int = 1
    missed: int = 0
    previous_side: float | None = None
    last_ocr: datetime | None = None
    candidates: list[Candidate] = field(default_factory=list)
    emitted: bool = False
    snapshot: Callable[[], bytes] | None = None
    failure_type: str | None = None
    previous_center: tuple[float, float] | None = None


@dataclass(frozen=True)
class FinalizedVehicle:
    client_passage_id: str
    track_id: int
    class_name: str
    crossed_at: datetime
    winner: Candidate | None
    issue: str | None
    readings: tuple[Candidate, ...] = ()
    snapshot: Callable[[], bytes] | None = None


def intersection_over_union(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0, x2 - x1) * max(0, y2 - y1)
    area_a = max(0, a[2] - a[0]) * max(0, a[3] - a[1])
    area_b = max(0, b[2] - b[0]) * max(0, b[3] - b[1])
    union = area_a + area_b - overlap
    return overlap / union if union else 0.0


# A box too weak to start a track still continues one. The detector's confidence in a vehicle it
# already follows dips in some frames (a white MPV seen from above, a car leaving the bottom of the
# view); dropping those boxes lost the vehicle, or its crossing just before the clip restarted.
CONTINUE_TRACK_CONFIDENCE = .1

# The plate readings that may confirm a plate are those of the last 1.5 s before the crossing. With
# all three models on this laptop's GPU the worker processes about 3 to 7 frames a second, so a
# shorter window (it was 0.8 s) often held a single reading and left a readable plate unconfirmed.
CANDIDATE_WINDOW_SECONDS = 1.5


class VehicleFlow:
    def __init__(self, line, direction="positive_to_negative", *, start_track_confidence=0, iou_threshold=.3,
                 min_hits=2, max_missed=10, line_margin=.005,
                 ocr_interval_seconds=.2, candidate_window_seconds=CANDIDATE_WINDOW_SECONDS):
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
        self.start_track_confidence = start_track_confidence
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
             # The detector's label for one vehicle can change from frame to frame (truk, bis,
             # mobil), so a track follows the box whatever its label.
             for index, detection in enumerate(detections)),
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
            if detections[index].confidence > track.confidence:
                track.class_name = detections[index].class_name
                track.confidence = detections[index].confidence
            track.hits += 1
            track.missed = 0
            matches.append((track, detections[index]))

        for track_id, track in list(self.tracks.items()):
            if track_id not in used_tracks:
                track.missed += 1
                # A track seen in one frame only is often a stray or doubled box; kept, it would
                # wait where it appeared and take over the next vehicle to pass there.
                if track.missed > (self.max_missed if track.hits >= self.min_hits else 0):
                    del self.tracks[track_id]
        for index, detection in enumerate(detections):
            if index in used_detections or detection.confidence < self.start_track_confidence:
                continue
            track = Track(self.next_track_id, str(uuid4()), detection.bbox,
                          detection.class_name, detection.confidence, timestamp)
            self.tracks[track.id] = track
            self.next_track_id += 1
            matches.append((track, detection))
        return matches

    def process_frame(self, timestamp: datetime, frame_size: tuple[int, int],
                      detections: list[VehicleDetection],
                      read_plates: Callable[[list[VehicleDetection]], list[dict]]):
        """Return finalized crossings; read_plates reads the plates in the boxes of the tracks due a reading."""
        outcomes = []
        matches = [(track, detection) for track, detection in self._assign(timestamp, detections) if not track.emitted]
        exit_sign = -1 if self.direction == "positive_to_negative" else 1

        def beyond_line(track, detection):
            # Judged by where the vehicle was before this frame, so the frame it crosses in is still read.
            side = track.previous_side if track.previous_side is not None else self._side(detection.bbox, frame_size)
            return exit_sign * side >= self.line_margin

        # A vehicle already beyond the line can no longer cross it in the entry direction. On a busy road
        # its plate reading took the frame time the approaching vehicles needed: the worker fell to about
        # four frames a second, and a car reached the line before a second reading confirmed its plate.
        due = [(track, detection) for track, detection in matches
               if (track.last_ocr is None or timestamp - track.last_ocr >= self.ocr_interval)
               and not beyond_line(track, detection)]
        # All plates of a frame are read together: one plate detector call per frame costs less than one per vehicle.
        readings = dict(zip((track.id for track, _ in due),
                            read_plates([detection for _, detection in due]) if due else []))
        for track, detection in matches:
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

            if track.id in readings:
                observation = readings[track.id]
                track.last_ocr = timestamp
                if observation and observation.get("snapshot"):
                    track.snapshot = observation["snapshot"]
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
                client_passage_id=track.client_passage_id, track_id=track.id, class_name=track.class_name,
                crossed_at=timestamp,
                winner=winner, issue=issue, readings=tuple(track.candidates),
                snapshot=winner.observation["snapshot"] if winner else track.snapshot,
            ))
        return outcomes
