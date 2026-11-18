from datetime import datetime, timedelta, timezone
import io
from uuid import uuid4
from PIL import Image
import pytest
from sqlalchemy import select, func
from app.db.models import GateCommand, Passage, Whitelist, utcnow
from app.db.session import SessionLocal
from app.services.maintenance import tick

WORKER = {"X-Device-Key": "test-worker-key"}
CONTROLLER = {"X-Device-Key": "test-controller-key"}


def moment(seconds_ago=0):
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()


def recognition_context(plate="KT 1234 US", confidence_ocr=.95, unconfirmed_reason=None):
    readings = [{"frame_id": f"frame-{i}", "timestamp": moment(.3 - .1 * i), "plate": plate,
                 "confidence_ocr": confidence_ocr, "confidence_detection": .98} for i in range(2)]
    return {"track_id": "track-1", "vehicle_class": "truk", "source": "real",
            "selected_frame_id": None if unconfirmed_reason else "frame-1",
            "readings": [] if unconfirmed_reason else readings, "unconfirmed_reason": unconfirmed_reason}


def confirmed_plate(plate="KT 1234 US", confidence_ocr=.95, **values):
    return {"plate": plate, "raw_ocr_text": plate.lower(), "confidence_ocr": confidence_ocr,
            "confidence_detection": .98, "model_version": "test-v1",
            "recognition_context": recognition_context(plate, confidence_ocr), **values}


def start(client, client_passage_id=None, camera_id="CAM-01", crossed_at=None):
    return client.post("/api/v1/passages", headers=WORKER, json={
        "client_passage_id": client_passage_id or str(uuid4()), "camera_id": camera_id,
        "crossed_at": crossed_at or moment()})


def send_plate(client, passage_id, payload=None):
    return client.post(f"/api/v1/passages/{passage_id}/confirmed-plate", headers=WORKER,
                       json=payload or confirmed_plate())


def send_failure(client, passage_id, failure_type="INVALID_RESULT", reason="insufficient_confirmation"):
    return client.post(f"/api/v1/passages/{passage_id}/recognition-failure", headers=WORKER, json={
        "failure_type": failure_type, "recognition_context": recognition_context(unconfirmed_reason=reason)})


def publish(client, payload=None, crossed_at=None):
    """Start a passage and send its confirmed plate, as the worker does for one vehicle."""
    started = start(client, crossed_at=crossed_at)
    assert started.status_code == 201, started.text
    return send_plate(client, started.json()["passage_id"], payload)


def jpeg(color="black"):
    image = io.BytesIO()
    Image.new("RGB", (20, 20), color).save(image, "JPEG")
    return image.getvalue()


def upload_snapshot(client, passage_id, content):
    return client.post(f"/api/v1/passages/{passage_id}/snapshot",
                       headers={**WORKER, "Content-Type": "image/jpeg"}, content=content)


def count(model):
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(model))


def test_each_vehicle_becomes_one_passage(system):
    for plate in ("KT 1234 US", "KT 9999 AA"):
        started = start(system)
        assert started.status_code == 201, started.text
        assert started.json()["status"] == "processing"
        passage_id = started.json()["passage_id"]
        assert upload_snapshot(system, passage_id, jpeg()).status_code == 201
        assert send_plate(system, passage_id, confirmed_plate(plate)).status_code == 200
    assert count(Passage) == 2
    with SessionLocal() as db:
        passages = db.scalars(select(Passage).order_by(Passage.id)).all()
    assert [p.plate for p in passages] == ["KT 1234 US", "KT 9999 AA"]
    assert all(p.status == "decided" and p.snapshot_id and p.crossed_at and p.decided_at for p in passages)
    assert all(p.model_version == "test-v1" and p.confidence_threshold == .70 for p in passages)
    assert passages[0].raw_ocr_text == "kt 1234 us"
    assert passages[0].recognition_context["readings"][0]["plate"] == "KT 1234 US"


def test_accepted_passage_gets_a_gate_command_the_gate_carries_out(system):
    response = publish(system)
    assert response.status_code == 200, response.text
    outcome = response.json()
    assert outcome["decision"] == "Diterima"
    assert outcome["reason"] == "WHITELIST_MATCH"
    assert outcome["owner_name"] == "Owner"
    assert outcome["gate_command_issued"] is True
    commands = system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json()
    assert [c["passage_id"] for c in commands] == [outcome["passage_id"]]
    url = f"/api/v1/gate-commands/{commands[0]['id']}/ack"
    assert system.post(url, headers=CONTROLLER, json={"status": "executed"}).status_code == 409
    assert system.post(url, headers=CONTROLLER, json={"status": "acknowledged"}).status_code == 200
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []
    assert system.post(url, headers=CONTROLLER, json={"status": "executed"}).status_code == 200
    assert system.post(url, headers=CONTROLLER, json={"status": "executed"}).status_code == 200
    assert system.post(url, headers=CONTROLLER, json={"status": "failed"}).status_code == 409


@pytest.mark.parametrize("plate,confidence,reason", [
    ("KT 9999 AA", .95, "PLATE_NOT_REGISTERED"),
    ("KT 1234 US", .95, "ENTRY_DISABLED"),
    ("KT 1234 US", .69, "LOW_CONFIDENCE"),
])
def test_rejected_passage_gets_no_gate_command(system, plate, confidence, reason):
    if reason == "ENTRY_DISABLED":
        with SessionLocal() as db:
            db.scalar(select(Whitelist)).status = False
            db.commit()
    response = publish(system, confirmed_plate(plate, confidence))
    assert response.status_code == 200, response.text
    assert response.json()["decision"] == "Ditolak"
    assert response.json()["reason"] == reason
    assert response.json()["gate_command_issued"] is False
    assert count(GateCommand) == 0
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []


def test_unconfirmed_plate_is_a_recognition_failure(system):
    passage_id = start(system).json()["passage_id"]
    failed = send_failure(system, passage_id)
    assert failed.status_code == 200, failed.text
    assert failed.json() == {"passage_id": passage_id, "status": "failed", "decision": None, "reason": None,
                             "owner_name": None, "failure_type": "INVALID_RESULT", "gate_command_issued": False}
    assert send_plate(system, passage_id).status_code == 409
    failures = system.get("/api/v1/inference-failures").json()
    assert [(f["id"], f["failure_type"], f["ocr_status"]) for f in failures] == [
        (passage_id, "INVALID_RESULT", "insufficient_confirmation")]
    assert system.get("/api/v1/logs").json()["total"] == 0
    assert count(GateCommand) == 0


def test_passage_not_completed_in_time_becomes_a_timed_out_recognition_failure(system):
    passage_id = start(system).json()["passage_id"]
    with SessionLocal() as db:
        db.get(Passage, passage_id).received_at = utcnow() - timedelta(seconds=10)
        db.commit()
    assert send_plate(system, passage_id).json()["error"]["code"] == "PASSAGE_CLOSED"
    tick()
    with SessionLocal() as db:
        passage = db.get(Passage, passage_id)
        assert (passage.status, passage.failure_type, passage.decision) == ("expired", "WORKER_TIMEOUT", None)
        assert passage.decided_at is not None
    assert system.get("/api/v1/inference-failures").json()[0]["failure_type"] == "WORKER_TIMEOUT"
    assert send_plate(system, passage_id).status_code == 409
    assert send_failure(system, passage_id).status_code == 409
    assert count(GateCommand) == 0


def test_republishing_a_passage_is_idempotent(system):
    client_passage_id, crossed_at = str(uuid4()), moment()
    first = start(system, client_passage_id, crossed_at=crossed_at)
    assert start(system, client_passage_id, crossed_at=crossed_at).json() == first.json()
    assert start(system, client_passage_id, crossed_at=moment(1)).status_code == 409
    passage_id = first.json()["passage_id"]
    snapshot = upload_snapshot(system, passage_id, jpeg())
    assert upload_snapshot(system, passage_id, jpeg()).json() == snapshot.json()
    assert upload_snapshot(system, passage_id, jpeg("white")).status_code == 409
    payload = confirmed_plate()
    decided = send_plate(system, passage_id, payload)
    assert send_plate(system, passage_id, payload).json() == decided.json()
    assert send_plate(system, passage_id, confirmed_plate("KT 9999 AA")).status_code == 409
    assert send_failure(system, passage_id).status_code == 409
    assert upload_snapshot(system, passage_id, jpeg()).json() == snapshot.json()
    assert (count(Passage), count(GateCommand)) == (1, 1)

    failed_id = start(system).json()["passage_id"]
    failure = send_failure(system, failed_id)
    assert send_failure(system, failed_id).json() == failure.json()
    assert send_failure(system, failed_id, "OCR_FAILED", None).status_code == 409
    assert upload_snapshot(system, failed_id, jpeg()).json()["error"]["code"] == "PASSAGE_CLOSED"


def test_devices_and_roles_are_enforced(system):
    passage_id = start(system).json()["passage_id"]
    assert system.post("/api/v1/passages", json={"client_passage_id": "x", "camera_id": "CAM-01",
                                                 "crossed_at": moment()}).status_code == 401
    assert system.post("/api/v1/passages", headers=CONTROLLER, json={
        "client_passage_id": "x", "camera_id": "CAM-01", "crossed_at": moment()}).status_code == 403
    assert system.post(f"/api/v1/passages/{passage_id}/confirmed-plate", headers=CONTROLLER,
                       json=confirmed_plate()).status_code == 403
    assert system.get("/api/v1/gate-commands/pending", headers=WORKER).status_code == 403
    assert start(system, camera_id="OTHER").status_code == 403
    assert start(system, crossed_at="2026-01-01T00:00:00").status_code == 400
    assert send_plate(system, 999999).status_code == 404
    response = send_plate(system, passage_id, confirmed_plate("???"))
    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code", "message", "field"}
    assert send_plate(system, passage_id, {"plate": "x"}).status_code == 400
    assert system.post("/api/v1/whitelist", headers={"Origin": "https://evil.example"},
                       json={"nomor_pelat": "KT 1 A", "nama_pemilik": "X"}).status_code == 403
    system.post("/api/v1/auth/logout")
    assert system.get("/api/v1/logs").status_code == 401
    system.post("/api/v1/auth/login", json={"username": "operator-2", "password": "test-password-123"})
    assert system.get("/api/v1/logs").status_code == 200
    assert system.get("/api/v1/whitelist").status_code == 200
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "KT 1 A", "nama_pemilik": "X"}).status_code == 403


def test_snapshot_is_served_only_to_signed_in_users(system):
    passage_id = start(system).json()["passage_id"]
    result = upload_snapshot(system, passage_id, jpeg())
    assert result.status_code == 201, result.text
    url = result.json()["snapshot_url"]
    assert system.get(url).status_code == 200
    assert send_plate(system, passage_id).status_code == 200
    assert system.get("/api/v1/logs").json()["items"][0]["snapshot_url"] == url
    system.post("/api/v1/auth/logout")
    assert system.get(url).status_code == 401


def test_whitelist_access_log_and_stats(system):
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": " kt  1234 us ", "nama_pemilik": "Other"}).status_code == 409
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "KT1234US", "nama_pemilik": "Other"}).status_code == 409
    entry = system.get("/api/v1/whitelist").json()["items"][0]
    assert system.patch(f"/api/v1/whitelist/{entry['id']}", json={"catatan": "updated"}).status_code == 200
    assert publish(system).status_code == 200
    assert publish(system).status_code == 200
    assert publish(system, confirmed_plate("KT 9999 AA")).status_code == 200
    send_failure(system, start(system).json()["passage_id"])
    assert system.get("/api/v1/logs", params={"q": "Owner", "page_size": 1}).json()["total"] == 2
    assert system.get("/api/v1/logs", params={"decision": "Ditolak"}).json()["total"] == 1
    assert system.get("/api/v1/logs", params={"q": "kt9999"}).json()["total"] == 1
    yesterday = (datetime.now(timezone(timedelta(hours=8))) - timedelta(days=1)).date().isoformat()
    assert system.get("/api/v1/logs", params={"date_from": yesterday, "date_to": yesterday}).json()["total"] == 0
    for sort in ("timestamp", "plate", "confidence_ocr", "response_ms"):
        assert system.get("/api/v1/logs", params={"sort": sort}).json()["total"] == 3
    stats = system.get("/api/v1/stats/daily")
    assert stats.status_code == 200, stats.text
    assert {k: stats.json()[k] for k in ("total_scans", "accepted", "rejected")} == {
        "total_scans": 3, "accepted": 2, "rejected": 1}
    assert stats.json()["avg_response_ms"] >= 0
    assert system.get("/api/v1/logs/999999").status_code == 404
    assert system.delete(f"/api/v1/whitelist/{entry['id']}").status_code == 204
    restore = {k: entry[k] for k in ("id", "nomor_pelat", "nama_pemilik", "status", "catatan")}
    assert system.post("/api/v1/whitelist", json=restore).status_code == 201


def test_plate_key_matches_spacing_variants(system):
    response = publish(system, confirmed_plate("KT1234US", raw_ocr_text="KT 1234 US"))
    assert response.status_code == 200, response.text
    assert response.json()["reason"] == "WHITELIST_MATCH"
    with SessionLocal() as db:
        stored = db.scalar(select(Passage))
        assert (stored.plate, stored.plate_key, stored.raw_ocr_text) == ("KT1234US", "KT1234US", "KT 1234 US")


def test_stale_and_expired_gate_commands_never_open_the_gate(system):
    # A command for a vehicle that crossed a minute ago could open the gate for the next one.
    late = publish(system, crossed_at=moment(60))
    assert late.json()["decision"] == "Diterima"
    assert late.json()["gate_command_issued"] is False
    assert publish(system).json()["gate_command_issued"] is True
    with SessionLocal() as db:
        db.scalar(select(GateCommand)).expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    tick()
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []
    assert system.get("/api/v1/gate-commands").json()[0]["status"] == "expired"


def test_passages_persist_across_api_restarts(system):
    assert publish(system).status_code == 200
    from app.main import app
    from fastapi.testclient import TestClient
    with TestClient(app, headers={"Origin": "http://localhost:5173"}) as restarted:
        restarted.post("/api/v1/auth/login", json={"username": "admin", "password": "test-password-123"})
        assert restarted.get("/api/v1/logs").json()["total"] == 1
    assert system.get("/health/live").json() == {"status": "ok"}
    assert system.get("/health/ready").json() == {"status": "ok"}
