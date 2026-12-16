from datetime import timedelta

from app.db.models import Device, Passage, utcnow
from app.db.session import SessionLocal
from app.services.maintenance import tick
from app.tests.test_api import (CONTROLLER, PASSAGE_FIELDS, WORKER, confirmed_plate, jpeg, moment, publish,
                                send_failure, send_plate, start, upload_snapshot)


def test_monitor_shows_the_decided_passage(system):
    started = start(system).json()
    upload_snapshot(system, started["passage_id"], jpeg())
    passage_id = send_plate(system, started["passage_id"]).json()["passage_id"]
    monitor = system.get("/api/v1/monitor/current").json()
    assert set(monitor) == {"checked_at", "recent_passages", "devices"}
    [current] = monitor["recent_passages"]
    assert set(current) == PASSAGE_FIELDS
    assert (current["id"], current["status"], current["confirmed_plate"]) == (passage_id, "decided", "KT 1234 US")
    assert (current["access_decision"], current["reason"], current["owner_name"]) == (
        "Diterima", "WHITELIST_MATCH", "Owner")
    assert current["snapshot_url"].startswith("/api/v1/snapshots/")
    assert (current["confirmation_count"], current["source"]) == (2, "real")
    assert current["gate_command_status"] == "issued"
    assert current["passage_latency_ms"] is None


def test_monitor_lists_a_queue_newest_first_with_each_gate_command(system):
    ids = [publish(system, confirmed_plate(plate)).json()["passage_id"]
           for plate in ("KT 1234 US", "KT 9999 AA", "KT 1234 US", "KT 9999 AA", "KT 1234 US", "KT 1234 US")]
    recent = system.get("/api/v1/monitor/current").json()["recent_passages"]
    assert [p["id"] for p in recent] == ids[:0:-1]
    assert [p["gate_command_status"] for p in recent] == ["issued", "issued", None, "issued", None]


def test_marking_a_passage_displayed_records_its_passage_latency(system):
    passage_id = publish(system, crossed_at=moment(1.5)).json()["passage_id"]
    assert system.post(f"/api/v1/passages/{passage_id}/displayed").status_code == 204
    with SessionLocal() as db:
        first = db.get(Passage, passage_id).displayed_at
    assert first is not None
    # The first display wins: a second browser or a refresh does not move it.
    assert system.post(f"/api/v1/passages/{passage_id}/displayed").status_code == 204
    with SessionLocal() as db:
        assert db.get(Passage, passage_id).displayed_at == first
    latency = system.get("/api/v1/monitor/current").json()["recent_passages"][0]["passage_latency_ms"]
    assert 1500 <= latency < 5000
    assert system.post("/api/v1/passages/999999/displayed").status_code == 404


def test_new_failure_does_not_masquerade_as_previous_access_decision(system):
    accepted = publish(system).json()
    failed_id = start(system).json()["passage_id"]
    assert send_failure(system, failed_id).status_code == 200
    monitor = system.get("/api/v1/monitor/current").json()
    current, previous = monitor["recent_passages"]
    assert (previous["id"], previous["access_decision"]) == (accepted["passage_id"], "Diterima")
    assert (current["id"], current["status"], current["access_decision"]) == (failed_id, "failed", None)
    assert (current["failure_type"], current["unconfirmed_reason"]) == ("PLATE_UNREADABLE", "insufficient_confirmation")
    assert system.post(f"/api/v1/passages/{failed_id}/displayed").status_code == 404
    system.post("/api/v1/auth/logout")
    assert system.get("/api/v1/monitor/current").status_code == 401


def test_low_confidence_passage_shows_its_plate_for_manual_handling(system):
    accepted = publish(system).json()["passage_id"]
    low = publish(system, confirmed_plate(confidence_ocr=.5)).json()["passage_id"]
    monitor = system.get("/api/v1/monitor/current").json()
    current, previous = monitor["recent_passages"]
    assert previous["id"] == accepted
    assert (current["id"], current["status"], current["failure_type"], current["access_decision"]) == (
        low, "failed", "LOW_CONFIDENCE", None)
    assert (current["confirmed_plate"], current["confidence_ocr"], current["gate_command_status"]) == (
        "KT 1234 US", .5, None)
    # Only an access decision is marked displayed; a recognition failure has no passage latency.
    assert system.post(f"/api/v1/passages/{low}/displayed").status_code == 404


def test_recognition_failures_list_the_passages_that_need_manual_handling(system):
    publish(system)
    unreadable = start(system).json()["passage_id"]
    send_failure(system, unreadable, "PLATE_UNREADABLE", None)
    no_plate = start(system).json()["passage_id"]
    send_failure(system, no_plate, "NO_PLATE_FOUND", None)
    failures = system.get("/api/v1/recognition-failures").json()
    assert all(set(f) == PASSAGE_FIELDS for f in failures)
    assert [(f["id"], f["status"], f["failure_type"]) for f in failures] == [
        (no_plate, "failed", "NO_PLATE_FOUND"), (unreadable, "failed", "PLATE_UNREADABLE")]


def test_timed_out_passage_shows_as_timed_out(system):
    passage_id = start(system).json()["passage_id"]
    with SessionLocal() as db:
        db.get(Passage, passage_id).received_at = utcnow() - timedelta(seconds=10)
        db.commit()
    tick()
    current = system.get("/api/v1/monitor/current").json()["recent_passages"][0]
    assert (current["status"], current["failure_type"]) == ("expired", "TIMED_OUT")
    assert system.get("/api/v1/recognition-failures").json()[0]["failure_type"] == "TIMED_OUT"


def test_todays_stats_average_the_passage_latency_of_displayed_passages(system):
    empty = system.get("/api/v1/stats/daily").json()
    assert (empty["passages"], empty["average_passage_latency_ms"]) == (0, None)
    shown = publish(system, crossed_at=moment(2)).json()["passage_id"]
    other = publish(system, crossed_at=moment(1)).json()["passage_id"]
    publish(system, confirmed_plate("KT 9999 AA"), crossed_at=moment(1))  # never displayed: not in the average
    send_failure(system, start(system).json()["passage_id"])
    with SessionLocal() as db:
        for passage_id, latency_ms in ((shown, 400), (other, 1000)):
            passage = db.get(Passage, passage_id)
            passage.displayed_at = passage.crossed_at + timedelta(milliseconds=latency_ms)
        db.commit()
    stats = system.get("/api/v1/stats/daily").json()
    assert stats == {"date": stats["date"], "passages": 4, "accepted": 2, "rejected": 1,
                     "average_passage_latency_ms": 700}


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
