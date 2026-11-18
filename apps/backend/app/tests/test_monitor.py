from datetime import timedelta, timezone

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db.models import utcnow
from app.db.session import engine
from app.tests.test_api import event, recognition, start_detection, submit, WORKER, CONTROLLER


def test_new_failure_does_not_masquerade_as_previous_authorization(system):
    accepted = submit(system).json()
    started = start_detection(system, "unreadable-passage").json()
    failure = system.post("/api/v1/inference-failures", headers=WORKER, json={
        "detection_id": started["detection_id"], "failure_type": "INVALID_RESULT",
        "detection_status": "vehicle_crossed", "ocr_status": "insufficient_confirmation",
        "timestamp": utcnow().replace(tzinfo=timezone.utc).isoformat()})
    assert failure.status_code == 201
    monitor = system.get("/api/v1/monitor/current").json()
    assert monitor["last_result"]["event"]["id"] == accepted["event"]["id"]
    assert monitor["current_passage"]["id"] == started["detection_id"]
    assert monitor["current_passage"]["status"] == "failed"
    assert monitor["current_passage"]["inference_id"] is None
    assert monitor["current_passage"]["ocr_status"] == "insufficient_confirmation"
    system.post("/api/v1/auth/logout")
    assert system.get("/api/v1/monitor/current").status_code == 401


def test_two_frames_and_selected_confidence_are_enforced_by_api(system):
    payload = event()
    context = recognition(payload)
    context["readings"] = context["readings"][1:]
    started = start_detection(system, payload["client_event_id"], recognition_context=context).json()
    body = {k: v for k, v in payload.items() if k not in {"client_event_id", "camera_id"}}
    body["detection_id"] = started["detection_id"]
    rejected = system.post("/api/v1/inferences", headers=WORKER, json=body)
    assert rejected.status_code == 422
    assert rejected.json()["error"]["code"] == "INSUFFICIENT_CONFIRMATION"
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []

    valid = event()
    started = start_detection(system, valid["client_event_id"], recognition_context=recognition(valid)).json()
    body.update(detection_id=started["detection_id"], timestamp=valid["timestamp"], confidence_ocr=.99)
    assert system.post("/api/v1/inferences", headers=WORKER, json=body).status_code == 422


def test_duplicate_capture_times_are_not_two_confirmations(system):
    payload = event()
    context = recognition(payload)
    context["readings"][0]["timestamp"] = context["readings"][1]["timestamp"]
    assert start_detection(system, payload["client_event_id"], recognition_context=context).status_code == 400


def test_post_crossing_readings_are_rejected(system):
    payload = event()
    context = recognition(payload)
    context["triggered_at"] = context["readings"][0]["timestamp"]
    assert start_detection(system, payload["client_event_id"], recognition_context=context).status_code == 400


def test_tied_plate_votes_cannot_authorize_access(system):
    payload = event()
    context = recognition(payload)
    captured = utcnow().replace(tzinfo=timezone.utc)
    for i in range(2):
        context["readings"].append({**context["readings"][0], "frame_id": f"other-{i}",
                                    "timestamp": (captured - timedelta(milliseconds=400 + i * 100)).isoformat(),
                                    "plate": "KT 9999 AA"})
    started = start_detection(system, payload["client_event_id"], recognition_context=context).json()
    body = {k: v for k, v in payload.items() if k not in {"client_event_id", "camera_id"}}
    body["detection_id"] = started["detection_id"]
    assert system.post("/api/v1/inferences", headers=WORKER, json=body).status_code == 422
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []


def test_readiness_is_separate_from_connectivity_and_scoped_to_worker(system):
    state = {"state": "blocked", "code": "GPU_UNAVAILABLE", "camera_state": "waiting"}
    assert system.post("/api/v1/devices/worker-01/heartbeat", headers=WORKER,
                       json={"runtime": state}).status_code == 200
    device = next(d for d in system.get("/api/v1/monitor/current").json()["devices"]
                  if d["device_id"] == "worker-01")
    assert device["status"] == "online"
    assert device["runtime"]["state"] == "blocked"
    assert device["runtime_reported_at"]
    assert system.post("/api/v1/devices/worker-01/heartbeat", headers=CONTROLLER,
                       json={"runtime": state}).status_code == 403
    assert system.get("/api/v1/worker/config", headers=WORKER).json()["camera_id"] == "CAM-01"
    assert system.get("/api/v1/worker/config", headers=CONTROLLER).status_code == 403


def test_migration_keeps_historical_context_unknown(system):
    config = Config("alembic.ini")
    command.downgrade(config, "0008")
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO detections (device_id,camera_id,client_event_id,started_at,status) "
                                    "VALUES ('worker-01','CAM-01','historical',UTC_TIMESTAMP(),'completed')"))
        command.upgrade(config, "head")
        with engine.connect() as connection:
            row = connection.execute(text("SELECT recognition_context,status FROM detections WHERE client_event_id='historical'")).one()
            assert row[0] is None
            assert row[1] == "completed"
    finally:
        command.upgrade(config, "head")
