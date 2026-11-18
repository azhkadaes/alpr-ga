from datetime import timezone

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db.models import utcnow
from app.db.session import engine
from app.tests.test_api import start_detection, submit, WORKER, CONTROLLER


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
