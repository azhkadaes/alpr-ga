from datetime import timedelta

from app.db.models import Device, Passage, utcnow
from app.db.session import SessionLocal
from app.services.maintenance import tick
from app.tests.test_api import CONTROLLER, WORKER, jpeg, publish, send_failure, send_plate, start, upload_snapshot

EVENT_FIELDS = {"id", "plate", "confidence_ocr", "confidence_detection", "timestamp", "camera_id",
                "snapshot_url", "response_ms"}
LOG_FIELDS = EVENT_FIELDS | {"inference_id", "whitelist_verified", "owner_name", "decision", "reason"}


def test_dashboard_reads_the_decided_passage_in_its_existing_shapes(system):
    started = start(system).json()
    upload_snapshot(system, started["passage_id"], jpeg())
    passage_id = send_plate(system, started["passage_id"]).json()["passage_id"]
    monitor = system.get("/api/v1/monitor/current").json()
    result = monitor["last_result"]
    assert set(result) == {"event", "log", "gate_open"}
    assert set(result["event"]) == EVENT_FIELDS
    assert set(result["log"]) == LOG_FIELDS
    assert result["gate_open"] is True
    assert result["event"]["id"] == result["log"]["inference_id"] == passage_id
    assert result["log"]["whitelist_verified"] is True
    assert result["event"]["snapshot_url"].startswith("/api/v1/snapshots/")
    current = monitor["current_passage"]
    assert (current["id"], current["status"], current["inference_id"]) == (passage_id, "completed", passage_id)
    assert current["confirmation_count"] == 2
    assert current["command_status"] == "issued"
    logs = system.get("/api/v1/logs").json()
    assert set(logs) == {"items", "total", "page", "page_size"}
    assert logs["items"] == [result["log"]]
    assert system.get(f"/api/v1/logs/{passage_id}").json() == result["log"]
    assert system.get("/api/v1/gate-commands").json()[0]["inference_id"] == passage_id

    assert system.post(f"/api/v1/inferences/{passage_id}/displayed").status_code == 204
    with SessionLocal() as db:
        assert db.get(Passage, passage_id).displayed_at is not None
    assert system.post("/api/v1/inferences/999999/displayed").status_code == 404


def test_new_failure_does_not_masquerade_as_previous_authorization(system):
    accepted = publish(system).json()
    failed_id = start(system).json()["passage_id"]
    assert send_failure(system, failed_id).status_code == 200
    monitor = system.get("/api/v1/monitor/current").json()
    assert monitor["last_result"]["event"]["id"] == accepted["passage_id"]
    assert monitor["current_passage"]["id"] == failed_id
    assert monitor["current_passage"]["status"] == "failed"
    assert monitor["current_passage"]["inference_id"] is None
    assert monitor["current_passage"]["ocr_status"] == "insufficient_confirmation"
    assert system.post(f"/api/v1/inferences/{failed_id}/displayed").status_code == 404
    system.post("/api/v1/auth/logout")
    assert system.get("/api/v1/monitor/current").status_code == 401


def test_timed_out_passage_shows_as_timed_out(system):
    passage_id = start(system).json()["passage_id"]
    with SessionLocal() as db:
        db.get(Passage, passage_id).received_at = utcnow() - timedelta(seconds=10)
        db.commit()
    tick()
    current = system.get("/api/v1/monitor/current").json()["current_passage"]
    assert (current["status"], current["failure_type"]) == ("timed_out", "WORKER_TIMEOUT")


def test_worker_health_follows_its_heartbeat(system):
    system.post("/api/v1/devices/worker-01/heartbeat", headers=WORKER)
    health = system.get("/api/v1/monitor/current").json()["devices"]
    assert next(d for d in health if d["device_id"] == "worker-01")["status"] == "online"
    with SessionLocal() as db:
        db.get(Device, "worker-01").last_heartbeat = utcnow() - timedelta(seconds=31)
        db.commit()
    tick()
    devices = system.get("/api/v1/monitor/current").json()["devices"]
    assert next(d for d in devices if d["device_id"] == "worker-01")["status"] == "disconnected"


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
