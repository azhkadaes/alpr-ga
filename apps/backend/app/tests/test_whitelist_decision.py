"""One test per branch of the access decision a confirmed plate or recognition failure leads to."""
from datetime import timedelta
import pytest
from sqlalchemy import select
from app.db.models import GateCommand, Passage, Whitelist, utcnow
from app.db.session import SessionLocal
from app.services.maintenance import tick
from app.tests.test_api import confirmed_plate, count, moment, publish, send_failure, send_plate, start


def decided(response, decision, reason, gate_command_issued):
    assert response.status_code == 200, response.text
    outcome = response.json()
    assert (outcome["status"], outcome["decision"], outcome["reason"], outcome["gate_command_issued"]) == (
        "decided", decision, reason, gate_command_issued)
    return outcome


def test_registered_active_plate_is_accepted_with_a_gate_command(system):
    outcome = decided(publish(system), "Diterima", "WHITELIST_MATCH", True)
    assert outcome["owner_name"] == "Owner"
    assert count(GateCommand) == 1


def test_unregistered_plate_is_rejected_without_a_gate_command(system):
    decided(publish(system, confirmed_plate("KT 9999 AA")), "Ditolak", "PLATE_NOT_REGISTERED", False)
    assert count(GateCommand) == 0


def test_inactive_entry_is_rejected_without_a_gate_command(system):
    with SessionLocal() as db:
        db.scalar(select(Whitelist)).status = False
        db.commit()
    outcome = decided(publish(system), "Ditolak", "ENTRY_DISABLED", False)
    assert outcome["owner_name"] == "Owner"
    assert count(GateCommand) == 0


def test_deleted_entry_counts_as_not_registered(system):
    entry = system.get("/api/v1/whitelist").json()["items"][0]
    assert system.delete(f"/api/v1/whitelist/{entry['id']}").status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(Whitelist)).deleted_at is not None
    outcome = decided(publish(system), "Ditolak", "PLATE_NOT_REGISTERED", False)
    assert outcome["owner_name"] is None
    assert count(GateCommand) == 0


def test_plate_read_below_the_confidence_threshold_is_a_recognition_failure(system):
    response = publish(system, confirmed_plate(confidence_ocr=.699))
    assert response.status_code == 200, response.text
    outcome = response.json()
    assert (outcome["status"], outcome["failure_type"], outcome["decision"], outcome["reason"], outcome["owner_name"],
            outcome["gate_command_issued"]) == ("failed", "LOW_CONFIDENCE", None, None, None, False)
    assert count(GateCommand) == 0


def test_plate_read_exactly_at_the_confidence_threshold_is_decided(system):
    decided(publish(system, confirmed_plate(confidence_ocr=.70)), "Diterima", "WHITELIST_MATCH", True)


@pytest.mark.parametrize("plate", ["???", "B 1", "1234 AB", "KT 0123 US"])
def test_plate_in_an_invalid_format_is_refused(system, plate):
    passage_id = start(system).json()["passage_id"]
    response = send_plate(system, passage_id, confirmed_plate(plate))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_PLATE_FORMAT"
    with SessionLocal() as db:
        assert db.get(Passage, passage_id).status == "processing"
    assert count(GateCommand) == 0


@pytest.mark.parametrize("plate", ["b1020zfn", " b 1020  zfn ", "B1020 ZFN"])
def test_plate_spacing_and_case_variants_match_the_whitelist_entry(system, plate):
    assert system.post("/api/v1/whitelist", json={"nomor_pelat": "B 1020 ZFN", "nama_pemilik": "Owner"}).status_code == 201
    decided(publish(system, confirmed_plate(plate)), "Diterima", "WHITELIST_MATCH", True)
    with SessionLocal() as db:
        stored = db.scalar(select(Passage))
        assert (stored.plate, stored.plate_key) == ("B 1020 ZFN", "B1020ZFN")


def test_accepted_plate_of_a_crossing_older_than_the_gate_command_ttl_gets_no_gate_command(system):
    decided(publish(system, crossed_at=moment(60)), "Diterima", "WHITELIST_MATCH", False)
    assert count(GateCommand) == 0


@pytest.mark.parametrize("failure_type,unconfirmed_reason", [
    ("NO_PLATE_FOUND", None), ("PLATE_UNREADABLE", "insufficient_confirmation")])
def test_passage_without_a_confirmed_plate_is_a_recognition_failure(system, failure_type, unconfirmed_reason):
    passage_id = start(system).json()["passage_id"]
    response = send_failure(system, passage_id, failure_type, unconfirmed_reason)
    assert response.status_code == 200, response.text
    outcome = response.json()
    assert (outcome["status"], outcome["failure_type"], outcome["decision"], outcome["gate_command_issued"]) == (
        "failed", failure_type, None, False)


def test_passage_not_finished_in_time_expires_as_timed_out(system):
    passage_id = start(system).json()["passage_id"]
    with SessionLocal() as db:
        db.get(Passage, passage_id).received_at = utcnow() - timedelta(seconds=10)
        db.commit()
    tick()
    with SessionLocal() as db:
        passage = db.get(Passage, passage_id)
        assert (passage.status, passage.failure_type, passage.decision) == ("expired", "TIMED_OUT", None)
    assert send_plate(system, passage_id).json()["error"]["code"] == "PASSAGE_CLOSED"
    assert count(GateCommand) == 0


def test_resending_the_same_plate_returns_the_same_outcome(system):
    passage_id, payload = start(system).json()["passage_id"], confirmed_plate()
    first = send_plate(system, passage_id, payload)
    assert send_plate(system, passage_id, payload).json() == first.json()
    assert count(GateCommand) == 1


def test_sending_a_different_plate_for_a_decided_passage_is_a_conflict(system):
    passage_id = start(system).json()["passage_id"]
    assert send_plate(system, passage_id).status_code == 200
    response = send_plate(system, passage_id, confirmed_plate("KT 9999 AA"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert count(GateCommand) == 1
