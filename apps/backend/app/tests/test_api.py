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
# One passage as the dashboard reads it, from the monitor and from the access log.
PASSAGE_FIELDS = {"id", "camera_id", "status", "crossed_at", "snapshot_url", "confirmed_plate", "confidence_ocr",
                  "confidence_detection", "access_decision", "reason", "owner_name", "failure_type",
                  "unconfirmed_reason", "source", "confirmation_count", "gate_command_status", "passage_latency_ms"}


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


def send_failure(client, passage_id, failure_type="PLATE_UNREADABLE", reason="insufficient_confirmation"):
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
    ("KT 1234", .95, "PLATE_NOT_REGISTERED"),  # A cut-off reading of the whitelisted KT 1234 US.
    ("KT 1234 US", .95, "ENTRY_DISABLED"),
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


def test_the_gate_controller_reads_the_latest_outcome_for_its_lcd(system):
    latest = lambda: system.get("/api/v1/gate-decisions/latest", headers=CONTROLLER).json()
    assert latest() is None
    accepted = publish(system).json()["passage_id"]
    assert latest() == {"passage_id": accepted, "plate": "KT 1234 US", "decision": "Diterima", "failure_type": None}
    rejected = publish(system, confirmed_plate("KT 9999 AA")).json()["passage_id"]
    assert latest()["decision"] == "Ditolak" and latest()["passage_id"] == rejected
    failed = start(system).json()["passage_id"]
    assert latest()["passage_id"] == rejected  # still processing: no outcome yet
    send_failure(system, failed)
    assert latest() == {"passage_id": failed, "plate": None, "decision": None, "failure_type": "PLATE_UNREADABLE"}
    assert system.get("/api/v1/gate-decisions/latest", headers=WORKER).status_code == 403


def test_whitelisted_plate_read_below_the_threshold_is_a_recognition_failure(system):
    started = start(system).json()["passage_id"]
    payload = confirmed_plate(confidence_ocr=.699)
    response = send_plate(system, started, payload)
    assert response.status_code == 200, response.text
    assert response.json() == {"passage_id": started, "status": "failed", "decision": None, "reason": None,
                               "owner_name": None, "failure_type": "LOW_CONFIDENCE", "gate_command_issued": False}
    assert count(GateCommand) == 0
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []
    # The security officer sees what was read and how confidently.
    failures = system.get("/api/v1/recognition-failures").json()
    assert [(f["id"], f["status"], f["failure_type"], f["confirmed_plate"], f["confidence_ocr"], f["access_decision"])
            for f in failures] == [(started, "failed", "LOW_CONFIDENCE", "KT 1234 US", .699, None)]
    assert ids(system, access_decision="none") == [started]
    assert ids(system, access_decision="Ditolak") == []
    assert system.get("/api/v1/stats/daily").json()["rejected"] == 0
    with SessionLocal() as db:
        stored = db.get(Passage, started)
        assert (stored.plate_key, stored.confidence_threshold, stored.decided_at is not None) == ("KT1234US", .70, True)
    assert send_plate(system, started, payload).json() == response.json()
    assert send_plate(system, started, confirmed_plate(confidence_ocr=.95)).status_code == 409
    assert send_failure(system, started).status_code == 409
    assert count(GateCommand) == 0
    # At the threshold the plate counts as confidently read.
    at_threshold = publish(system, confirmed_plate(confidence_ocr=.70)).json()
    assert (at_threshold["decision"], at_threshold["gate_command_issued"]) == ("Diterima", True)


def test_unconfirmed_plate_is_a_recognition_failure(system):
    passage_id = start(system).json()["passage_id"]
    failed = send_failure(system, passage_id)
    assert failed.status_code == 200, failed.text
    assert failed.json() == {"passage_id": passage_id, "status": "failed", "decision": None, "reason": None,
                             "owner_name": None, "failure_type": "PLATE_UNREADABLE", "gate_command_issued": False}
    assert send_plate(system, passage_id).status_code == 409
    failures = system.get("/api/v1/recognition-failures").json()
    assert [(f["id"], f["failure_type"], f["unconfirmed_reason"]) for f in failures] == [
        (passage_id, "PLATE_UNREADABLE", "insufficient_confirmation")]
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
        assert (passage.status, passage.failure_type, passage.decision) == ("expired", "TIMED_OUT", None)
        assert passage.decided_at is not None
    assert system.get("/api/v1/recognition-failures").json()[0]["failure_type"] == "TIMED_OUT"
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
    assert upload_snapshot(system, passage_id, jpeg("white")).json() == snapshot.json()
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
    assert send_failure(system, failed_id, "NO_PLATE_FOUND", None).status_code == 409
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
    assert system.get("/api/v1/passages").status_code == 401
    assert system.get(f"/api/v1/passages/{passage_id}").status_code == 401
    system.post("/api/v1/auth/login", json={"username": "operator-2", "password": "test-password-123"})
    assert system.get("/api/v1/passages").status_code == 200
    assert system.get("/api/v1/whitelist").status_code == 200
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "KT 1 A", "nama_pemilik": "X"}).status_code == 403


def test_a_passages_snapshot_opens_from_the_access_log_only_when_signed_in(system):
    passage_id = start(system).json()["passage_id"]
    result = upload_snapshot(system, passage_id, jpeg())
    assert result.status_code == 201, result.text
    assert send_plate(system, passage_id).status_code == 200
    url = system.get("/api/v1/passages").json()["items"][0]["snapshot_url"]
    assert url == result.json()["snapshot_url"]
    assert system.get(f"/api/v1/passages/{passage_id}").json()["snapshot_url"] == url
    snapshot = system.get(url)
    assert (snapshot.status_code, snapshot.headers["content-type"]) == (200, "image/jpeg")
    system.post("/api/v1/auth/logout")
    assert system.get(url).status_code == 401


def test_whitelist(system):
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": " kt  1234 us ", "nama_pemilik": "Other"}).status_code == 409
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "KT1234US", "nama_pemilik": "Other"}).status_code == 409
    entry = system.get("/api/v1/whitelist").json()["items"][0]
    assert system.patch(f"/api/v1/whitelist/{entry['id']}", json={"catatan": "updated"}).status_code == 200
    assert system.delete(f"/api/v1/whitelist/{entry['id']}").status_code == 204
    restore = {k: entry[k] for k in ("id", "nomor_pelat", "nama_pemilik", "status", "catatan")}
    assert system.post("/api/v1/whitelist", json=restore).status_code == 201


def test_a_whitelist_entry_is_stored_with_canonical_spacing(system):
    added = system.post("/api/v1/whitelist", json={"nomor_pelat": "b1134rfw", "nama_pemilik": "Owner"}).json()
    assert added["nomor_pelat"] == "B 1134 RFW"
    changed = system.patch(f"/api/v1/whitelist/{added['id']}", json={"nomor_pelat": "b1135 rfw"}).json()
    assert changed["nomor_pelat"] == "B 1135 RFW"


def test_a_whitelist_entry_must_follow_the_plate_format(system):
    response = system.post("/api/v1/whitelist", json={"nomor_pelat": "B 1", "nama_pemilik": "Owner"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_PLATE_FORMAT"
    assert response.json()["error"]["field"] == "nomor_pelat"


def test_the_whitelist_total_matches_its_entries_across_pages_and_changes(system):
    def listed():
        pages = [system.get("/api/v1/whitelist", params={"page": page, "page_size": 100}).json() for page in (1, 2)]
        entries = {entry["id"]: entry for page in pages for entry in page["items"]}
        assert {page["total"] for page in pages} == {len(entries)}
        return entries

    for number in range(1, 121):
        assert system.post("/api/v1/whitelist", json={"nomor_pelat": f"B {number} AA", "nama_pemilik": "Owner"}).status_code == 201
    entries = listed()
    assert len(entries) == 121
    entry = next(iter(entries.values()))
    url = f"/api/v1/whitelist/{entry['id']}"
    system.patch(url, json={"status": False})
    assert len(listed()) == 121
    assert listed()[entry["id"]]["status"] is False
    system.delete(url)
    assert len(listed()) == 120
    restore = {k: entry[k] for k in ("id", "nomor_pelat", "nama_pemilik", "status", "catatan")}
    assert system.post("/api/v1/whitelist", json=restore).status_code == 201
    assert len(listed()) == 121


def test_deleting_an_entry_older_than_the_plate_format_can_be_undone(system):
    with SessionLocal() as db:
        db.add(Whitelist(nomor_pelat="B 1", plate_key="B1", nama_pemilik="Owner"))
        db.commit()
    entry = next(e for e in system.get("/api/v1/whitelist").json()["items"] if e["nomor_pelat"] == "B 1")
    assert system.delete(f"/api/v1/whitelist/{entry['id']}").status_code == 204
    restore = {k: entry[k] for k in ("id", "nomor_pelat", "nama_pemilik", "status", "catatan")}
    assert system.post("/api/v1/whitelist", json=restore).status_code == 201


def test_upgrading_rewrites_saved_plates_with_canonical_spacing(system):
    from alembic import command
    from alembic.config import Config
    config = Config("alembic.ini")
    command.downgrade(config, "0003")
    with SessionLocal() as db:
        db.add_all([Whitelist(nomor_pelat="B1134RFW", plate_key="B1134RFW", nama_pemilik="Owner"),
                    Whitelist(nomor_pelat="B 1", plate_key="B1", nama_pemilik="Owner")])
        db.commit()
    command.upgrade(config, "head")
    with SessionLocal() as db:
        assert set(db.scalars(select(Whitelist.nomor_pelat))) == {"KT 1234 US", "B 1134 RFW", "B 1"}


def access_log(system, **params):
    return system.get("/api/v1/passages", params=params).json()


def ids(system, **params):
    return [passage["id"] for passage in access_log(system, **params)["items"]]


def test_access_log_lists_access_decisions_and_recognition_failures(system):
    accepted = publish(system, crossed_at=moment(3)).json()["passage_id"]
    accepted_again = publish(system, confirmed_plate(confidence_ocr=.9), crossed_at=moment(2)).json()["passage_id"]
    rejected = publish(system, confirmed_plate("KT 9999 AA"), crossed_at=moment(1)).json()["passage_id"]
    failed = start(system).json()["passage_id"]
    send_failure(system, failed)
    start(system)  # still processing: the monitor shows it, the access log does not yet
    log = access_log(system)
    assert log["total"] == 4
    assert all(set(passage) == PASSAGE_FIELDS for passage in log["items"])
    assert ids(system) == [failed, rejected, accepted_again, accepted]
    failure, decided = log["items"][0], log["items"][3]
    assert (failure["status"], failure["access_decision"], failure["confirmed_plate"]) == ("failed", None, None)
    assert (failure["failure_type"], failure["unconfirmed_reason"]) == ("PLATE_UNREADABLE", "insufficient_confirmation")
    assert (decided["confirmed_plate"], decided["access_decision"], decided["reason"], decided["owner_name"]) == (
        "KT 1234 US", "Diterima", "WHITELIST_MATCH", "Owner")
    assert decided["gate_command_status"] == "issued"
    assert system.get(f"/api/v1/passages/{failed}").json() == failure
    assert system.get(f"/api/v1/passages/{accepted}").json() == decided
    assert system.get("/api/v1/passages/999999").status_code == 404


def test_access_log_filters_by_access_decision_plate_and_crossing_date(system):
    accepted = publish(system).json()["passage_id"]
    rejected = publish(system, confirmed_plate("KT 9999 AA")).json()["passage_id"]
    failed = start(system).json()["passage_id"]
    send_failure(system, failed, "NO_PLATE_FOUND", None)
    assert ids(system, access_decision="Diterima") == [accepted]
    assert ids(system, access_decision="Ditolak") == [rejected]
    # Recognition failures have no access decision and need manual handling.
    assert ids(system, access_decision="none") == [failed]
    assert system.get("/api/v1/passages", params={"access_decision": "LOW_CONFIDENCE"}).status_code == 400
    assert ids(system, q="Owner") == [accepted]
    assert ids(system, q="kt9999") == [rejected]
    assert ids(system, q="9999 a") == [rejected]
    assert access_log(system, page_size=1)["total"] == 3
    local = timezone(timedelta(hours=8))
    today = datetime.now(local).date().isoformat()
    yesterday = (datetime.now(local) - timedelta(days=1)).date().isoformat()
    assert ids(system, date_from=yesterday, date_to=yesterday) == []
    assert ids(system, date_from=today, date_to=today) == [failed, rejected, accepted]
    assert ids(system, date_from=yesterday) == [failed, rejected, accepted]
    assert system.get("/api/v1/passages", params={"date_from": today, "date_to": yesterday}).status_code == 400


def test_access_log_sorts_by_crossing_plate_confidence_and_passage_latency(system):
    accepted = publish(system, crossed_at=moment(3)).json()["passage_id"]
    accepted_again = publish(system, confirmed_plate(confidence_ocr=.9), crossed_at=moment(2)).json()["passage_id"]
    rejected = publish(system, confirmed_plate("KT 9999 AA"), crossed_at=moment(1)).json()["passage_id"]
    failed = start(system).json()["passage_id"]
    send_failure(system, failed)
    with SessionLocal() as db:
        for passage_id, latency_ms in ((accepted, 400), (rejected, 1000)):
            passage = db.get(Passage, passage_id)
            passage.displayed_at = passage.crossed_at + timedelta(milliseconds=latency_ms)
        db.commit()
    assert ids(system, sort="crossed_at", order="asc") == [accepted, accepted_again, rejected, failed]
    assert ids(system, sort="confirmed_plate", order="asc") == [failed, accepted_again, accepted, rejected]
    assert ids(system, sort="confidence_ocr") == [rejected, accepted, accepted_again, failed]
    # A passage never displayed has no passage latency and sorts after the measured ones.
    assert ids(system, sort="passage_latency_ms") == [rejected, accepted, failed, accepted_again]
    latencies = [p["passage_latency_ms"] for p in access_log(system, sort="passage_latency_ms")["items"]]
    assert latencies == [1000, 400, None, None]


def test_plate_key_matches_spacing_variants(system):
    response = publish(system, confirmed_plate("KT1234US", raw_ocr_text="KT 1234 US"))
    assert response.status_code == 200, response.text
    assert response.json()["reason"] == "WHITELIST_MATCH"
    with SessionLocal() as db:
        stored = db.scalar(select(Passage))
        assert (stored.plate, stored.plate_key, stored.raw_ocr_text) == ("KT 1234 US", "KT1234US", "KT 1234 US")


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
    recent = system.get("/api/v1/monitor/current").json()["recent_passages"]
    assert [p["gate_command_status"] for p in recent] == ["expired", None]


def test_a_gate_command_waiting_for_the_gate_to_close_does_not_expire(system):
    assert publish(system).json()["gate_command_issued"] is True
    command = system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json()[0]
    url = f"/api/v1/gate-commands/{command['id']}/ack"
    with SessionLocal() as db:
        db.scalar(select(GateCommand)).expires_at = utcnow() + timedelta(seconds=1)
        db.commit()
    waiting = system.post(url, headers=CONTROLLER, json={"status": "waiting"})
    assert waiting.status_code == 200, waiting.text
    with SessionLocal() as db:
        assert db.scalar(select(GateCommand)).expires_at > utcnow() + timedelta(seconds=5)
    # Still pending, so the controller gets it again; without the controller it expires as before.
    assert [c["id"] for c in system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json()] == [command["id"]]
    assert system.post(url, headers=CONTROLLER, json={"status": "acknowledged"}).status_code == 200
    assert system.post(url, headers=CONTROLLER, json={"status": "waiting"}).status_code == 409


def test_a_queue_of_passages_each_gets_its_own_decision_and_command(system):
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "B 1134 RFW", "nama_pemilik": "Owner"}).status_code == 201
    first = publish(system, confirmed_plate("KT 1234 US")).json()
    rejected = publish(system, confirmed_plate("KT 9999 AA")).json()
    unread = start(system).json()["passage_id"]
    assert send_failure(system, unread).status_code == 200
    last = publish(system, confirmed_plate("B1134 RFW")).json()
    assert [p["decision"] for p in (first, rejected, last)] == ["Diterima", "Ditolak", "Diterima"]
    commands = system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json()
    assert [c["passage_id"] for c in commands] == [first["passage_id"], last["passage_id"]]


def test_passages_persist_across_api_restarts(system):
    assert publish(system).status_code == 200
    from app.main import app
    from fastapi.testclient import TestClient
    with TestClient(app, headers={"Origin": "http://localhost:5173"}) as restarted:
        restarted.post("/api/v1/auth/login", json={"username": "admin", "password": "test-password-123"})
        assert restarted.get("/api/v1/passages").json()["total"] == 1
    assert system.get("/health/live").json() == {"status": "ok"}
    assert system.get("/health/ready").json() == {"status": "ok"}


def test_the_live_frame_is_the_workers_latest_jpeg_and_only_for_signed_in_users(system, monkeypatch):
    from app.api.v1.routes import runtime
    put = lambda content, headers=WORKER: system.put(  # noqa: E731
        "/api/v1/worker/live-frame", headers={**headers, "Content-Type": "image/jpeg"}, content=content)
    url = "/api/v1/cameras/CAM-01/live-frame"
    assert system.get(url).status_code == 404
    assert put(jpeg()).status_code == 204
    assert put(jpeg("white")).status_code == 204
    frame = system.get(url)
    assert (frame.status_code, frame.headers["content-type"], frame.content) == (200, "image/jpeg", jpeg("white"))
    assert put(b"not a jpeg").status_code == 400
    assert put(jpeg(), CONTROLLER).status_code == 403
    # A worker that stops sending leaves no frame to show.
    monkeypatch.setattr(runtime, "LIVE_FRAME_MAX_AGE_SECONDS", -1)
    assert system.get(url).status_code == 404
    system.post("/api/v1/auth/logout")
    assert system.get(url).status_code == 401
