from datetime import datetime, timedelta, timezone
import io

from PIL import Image

from app.worker.burst import Candidate, choose_candidate
from app.worker.run import publish_passage
from app.worker.vehicle_flow import FinalizedVehicle


def observation(plate="KT 1234 US", image=b"frame-1", sharpness=40.0,
                ocr=.9, detection=.9, width=100, height=30, clipped=False, raw=None):
    return {"plate": plate, "raw_ocr_text": raw or plate.lower(), "confidence_ocr": ocr,
            "confidence_detection": detection, "detection_threshold": .25,
            "snapshot": lambda: image, "sharpness": sharpness, "plate_width": width,
            "plate_height": height, "crop_clipped": clipped}


def candidate(**values):
    return Candidate(datetime.now(timezone.utc), observation(**values))


def test_sharper_matching_frame_keeps_its_own_ocr_and_image():
    blurred = candidate(image=b"blurred", sharpness=5, ocr=.95)
    sharp = candidate(image=b"sharp", sharpness=80, ocr=.88)
    winner, issue = choose_candidate([blurred, sharp])
    assert issue is None
    assert winner is sharp
    assert winner.observation["snapshot"]() == b"sharp"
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
    assert winner.observation["snapshot"]() == b"last"


def test_ambiguous_or_unusable_burst_has_no_winner():
    assert choose_candidate([candidate(plate="KT 1234 US"),
                             candidate(plate="KT 1234 UA")])[1] == "ambiguous_plate"
    assert choose_candidate([candidate(width=10), candidate(clipped=True),
                             candidate(sharpness=0)])[1] == "no_acceptable_candidate"


class FakePublisher:
    def __init__(self):
        self.calls = []

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if path == "passages":
            return {"passage_id": 41, "status": "processing"}
        return {}


def test_repeated_capture_does_not_count_twice():
    reading = candidate()
    assert choose_candidate([reading, reading])[1] == "insufficient_confirmation"


def test_confirmed_plate_is_published_as_one_passage_with_its_crossing_time_and_image():
    now = datetime.now(timezone.utc)
    readings = (Candidate(now - timedelta(milliseconds=200), observation(image=b"first", sharpness=10)),
                Candidate(now - timedelta(milliseconds=100), observation(image=b"selected", sharpness=90)))
    winner, issue = choose_candidate(readings)
    crossing = FinalizedVehicle("passage-1", 8, "truk", now, winner, issue, readings, winner.observation["snapshot"])
    publisher = FakePublisher()
    assert publish_passage(crossing, publisher, "test-v1", "CAM-01") == "KT 1234 US"
    assert [path for _, path, _ in publisher.calls] == [
        "passages", "passages/41/snapshot", "passages/41/confirmed-plate"]
    assert publisher.calls[0][2]["json"] == {"client_passage_id": "passage-1", "camera_id": "CAM-01",
                                             "crossed_at": now.isoformat()}
    assert publisher.calls[1][2]["content"] == b"selected"
    plate = publisher.calls[2][2]["json"]
    assert (plate["plate"], plate["raw_ocr_text"], plate["model_version"]) == ("KT 1234 US", "kt 1234 us", "test-v1")
    context = plate["recognition_context"]
    assert context["track_id"] == "8"
    assert len({reading["timestamp"] for reading in context["readings"]}) == 2
    assert context["selected_frame_id"] == winner.timestamp.isoformat()
    assert context["unconfirmed_reason"] is None


def test_unconfirmed_plate_is_published_as_a_recognition_failure_with_its_snapshot():
    now = datetime.now(timezone.utc)
    crossing = FinalizedVehicle("passage-2", 9, "truk", now, None,
                                "insufficient_confirmation", (candidate(),), lambda: b"review-image")
    publisher = FakePublisher()
    assert publish_passage(crossing, publisher, "test-v1", "CAM-01") is None
    assert [path for _, path, _ in publisher.calls] == [
        "passages", "passages/41/snapshot", "passages/41/recognition-failure"]
    assert publisher.calls[1][2]["content"] == b"review-image"
    failure = publisher.calls[-1][2]["json"]
    assert failure["failure_type"] == "PLATE_UNREADABLE"
    assert failure["recognition_context"]["unconfirmed_reason"] == "insufficient_confirmation"


def test_plate_not_found_keeps_the_worker_failure_type():
    crossing = FinalizedVehicle("passage-3", 10, "mobil", datetime.now(timezone.utc), None, "NO_PLATE_FOUND")
    publisher = FakePublisher()
    assert publish_passage(crossing, publisher, "test-v1", "CAM-01") is None
    assert [path for _, path, _ in publisher.calls] == ["passages", "passages/41/recognition-failure"]
    failure = publisher.calls[-1][2]["json"]
    assert failure["failure_type"] == "NO_PLATE_FOUND"
    assert failure["recognition_context"]["unconfirmed_reason"] is None


class ApiPublisher:
    """Sends the worker's requests to the test API with the worker's device key."""
    def __init__(self, client):
        self.client = client

    def request(self, method, path, headers=None, **kwargs):
        response = self.client.request(method, f"/api/v1/{path}",
                                       headers={"X-Device-Key": "test-worker-key", **(headers or {})}, **kwargs)
        response.raise_for_status()
        return response.json()


def test_worker_publishes_one_passage_per_vehicle_through_the_api(system):
    image = io.BytesIO()
    Image.new("RGB", (20, 20)).save(image, "JPEG")
    now = datetime.now(timezone.utc)
    readings = (Candidate(now - timedelta(milliseconds=200), observation(image=image.getvalue())),
                Candidate(now - timedelta(milliseconds=100), observation(image=image.getvalue())))
    winner, _ = choose_candidate(readings)
    accepted = FinalizedVehicle("vehicle-1", 1, "truk", now, winner, None, readings, winner.observation["snapshot"])
    unconfirmed = FinalizedVehicle("vehicle-2", 2, "mobil", now, None, "ambiguous_plate", (), image.getvalue)
    publisher = ApiPublisher(system)
    assert publish_passage(accepted, publisher, "test-v1", "CAM-01") == "KT 1234 US"
    assert publish_passage(unconfirmed, publisher, "test-v1", "CAM-01") is None
    # A retried publish after a lost response must not create a second passage.
    assert publish_passage(accepted, publisher, "test-v1", "CAM-01") == "KT 1234 US"
    accepted_passages = system.get("/api/v1/passages", params={"access_decision": "Diterima"}).json()
    assert accepted_passages["total"] == 1
    assert accepted_passages["items"][0]["crossed_at"] == now.isoformat().replace("+00:00", "Z")
    failures = system.get("/api/v1/recognition-failures").json()
    assert [(f["failure_type"], f["unconfirmed_reason"]) for f in failures] == [("PLATE_UNREADABLE", "ambiguous_plate")]
    assert accepted_passages["items"][0]["gate_command_status"] == "issued"


def test_the_simulated_worker_crosses_its_own_line_whatever_the_camera_calibration(system, monkeypatch):
    import sys
    import threading
    from app.db.models import Camera
    from app.db.session import SessionLocal
    from app.worker import run
    from app.worker.settings import WorkerSettings
    # The stand-in clip's approach line: horizontal, which the simulated vehicle never crosses.
    with SessionLocal() as db:
        db.get(Camera, "CAM-01").config = {"crossing": {"line": [[.1, .65], [.85, .65]],
                                                        "direction": "negative_to_positive"}}
        db.commit()

    class SystemPublisher(ApiPublisher):
        def __init__(self, base_url, key):
            super().__init__(system)

        def close(self):
            pass

    monkeypatch.setattr(run, "Publisher", SystemPublisher)
    monkeypatch.setattr(run, "WorkerSettings", lambda: WorkerSettings(worker_api_key="test-worker-key"))
    monkeypatch.setattr(sys, "argv", ["app.worker.run", "--adapter", "simulated",
                                      "--failure", "PLATE_UNREADABLE", "--once"])
    # A worker that never sees a crossing would wait forever, so it runs where the test can stop waiting.
    worker = threading.Thread(target=run.main, daemon=True)
    worker.start()
    worker.join(timeout=10)
    assert not worker.is_alive()
    failures = system.get("/api/v1/recognition-failures").json()
    assert [(f["failure_type"], f["source"]) for f in failures] == [("PLATE_UNREADABLE", "simulated")]
