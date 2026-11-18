from datetime import datetime, timedelta, timezone
import time

from app.worker.burst import Candidate, choose_candidate, collect_frames, spaced_frames
from app.worker.run import publish_vehicle
from app.worker.vehicle_flow import FinalizedVehicle


def observation(plate="KT 1234 US", image=b"frame-1", sharpness=40.0,
                ocr=.9, detection=.9, width=100, height=30, clipped=False, raw=None):
    return {"plate": plate, "raw_ocr_text": raw or plate.lower(), "confidence_ocr": ocr,
            "confidence_detection": detection, "detection_threshold": .25,
            "image": image, "sharpness": sharpness, "plate_width": width,
            "plate_height": height, "crop_clipped": clipped}


def candidate(**values):
    return Candidate(datetime.now(timezone.utc), observation(**values))


def test_sharper_matching_frame_keeps_its_own_ocr_and_image():
    blurred = candidate(image=b"blurred", sharpness=5, ocr=.95)
    sharp = candidate(image=b"sharp", sharpness=80, ocr=.88)
    winner, issue = choose_candidate([blurred, sharp])
    assert issue is None
    assert winner is sharp
    assert winner.observation["image"] == b"sharp"
    assert winner.observation["raw_ocr_text"] == "kt 1234 us"


def test_reliable_ocr_wins_when_both_matching_images_are_clear():
    high_ocr = candidate(image=b"high-ocr", sharpness=60, ocr=.95)
    low_ocr = candidate(image=b"low-ocr", sharpness=90, ocr=.69)
    winner, issue = choose_candidate([high_ocr, low_ocr])
    assert issue is None
    assert winner is high_ocr


def test_majority_plate_beats_one_more_confident_error():
    choices = [candidate(plate="KT 1234 US", image=b"first", ocr=.90),
               candidate(plate="KT 1234 UA", image=b"wrong", ocr=.99),
               candidate(plate="KT 1234 US", image=b"last", ocr=.89, sharpness=90)]
    winner, issue = choose_candidate(choices)
    assert issue is None
    assert winner.plate == "KT 1234 US"
    assert winner.observation["image"] == b"last"


def test_ambiguous_or_unusable_burst_has_no_winner():
    assert choose_candidate([candidate(plate="KT 1234 US"),
                             candidate(plate="KT 1234 UA")])[1] == "ambiguous_plate"
    assert choose_candidate([candidate(width=10), candidate(clipped=True),
                             candidate(sharpness=0)])[1] == "no_acceptable_candidate"
    assert spaced_frames(list(range(6))) == [0, 2, 5]


def test_collection_discards_stale_frames():
    first = datetime.now(timezone.utc)

    class Capture:
        def __init__(self):
            self.items = [(first, "stale"), (first + timedelta(milliseconds=1), "fresh")]

        def take(self):
            return self.items.pop(0) if self.items else None

    frames = collect_frames((first, "first"), Capture(), count=3, window_ms=100,
                            sample_interval=0)
    assert [frame for _, frame in frames] == ["first", "fresh"]


class FakePublisher:
    def __init__(self):
        self.calls = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if path == "detections/start":
            return {"detection_id": 41}
        return {}


def test_repeated_capture_does_not_count_twice():
    reading = candidate()
    assert choose_candidate([reading, reading])[1] == "insufficient_confirmation"


def test_publication_keeps_selected_image_and_ocr_attached_to_crossing():
    now = datetime.now(timezone.utc)
    readings = (Candidate(now - timedelta(milliseconds=200), observation(image=b"first", sharpness=10)),
                Candidate(now - timedelta(milliseconds=100), observation(image=b"selected", sharpness=90)))
    winner, issue = choose_candidate(readings)
    event = FinalizedVehicle("passage-1", 8, "truk", now, 100, winner, issue, readings, winner.observation["image"])
    publisher = FakePublisher()
    assert publish_vehicle(event, publisher, "test-v1", "CAM-01") == "KT 1234 US"
    paths = [path for _, path, _ in publisher.calls]
    assert paths == ["detections/start", "detections/41/snapshot", "inferences"]
    context = publisher.calls[0][2]["json"]["recognition_context"]
    assert context["track_id"] == "8"
    assert len({reading["timestamp"] for reading in context["readings"]}) == 2
    assert context["selected_frame_id"] == winner.timestamp.isoformat()
    assert publisher.calls[1][2]["content"] == b"selected"
    assert publisher.calls[2][2]["json"]["timestamp"] == winner.timestamp.isoformat()


def test_unconfirmed_crossing_keeps_available_evidence_and_reports_failure():
    now = datetime.now(timezone.utc)
    event = FinalizedVehicle("passage-2", 9, "truk", now, 0, None,
                             "insufficient_confirmation", (candidate(),), b"review-image")
    publisher = FakePublisher()
    assert publish_vehicle(event, publisher, "test-v1", "CAM-01") is None
    assert [path for _, path, _ in publisher.calls] == [
        "detections/start", "detections/41/snapshot", "inference-failures"]
    assert publisher.calls[-1][2]["json"]["ocr_status"] == "insufficient_confirmation"
