from datetime import datetime, timedelta, timezone
import io
from uuid import uuid4
from PIL import Image
import pytest
from sqlalchemy import select, func
from app.db.models import *
from app.db.session import SessionLocal
from app.services.maintenance import tick, cleanup

WORKER = {"X-Device-Key":"test-worker-key"}
CONTROLLER = {"X-Device-Key":"test-controller-key"}

def event(**values):
    return {"plate":"KT 1234 US", "confidence_ocr":.95, "confidence_detection":.98,
            "timestamp":utcnow().replace(tzinfo=timezone.utc).isoformat(), "camera_id":"CAM-01",
            "response_ms":100, "client_event_id":str(uuid4()), **values}

def recognition(payload):
    captured = datetime.fromisoformat(payload["timestamp"])
    return {"track_id": "test-track", "vehicle_class": "truk", "source": "real",
            "triggered_at": payload["timestamp"], "selected_frame_id": "frame-2",
            "readings": [{"frame_id": f"frame-{i + 1}",
                          "timestamp": (captured - timedelta(milliseconds=100 * (1-i))).isoformat(),
                          "plate": payload["plate"], "confidence_ocr": payload["confidence_ocr"],
                          "confidence_detection": payload["confidence_detection"]} for i in range(2)]}


def start_detection(client, client_event_id, camera_id="CAM-01", recognition_context=None):
    return client.post("/api/v1/detections/start", headers=WORKER,
        json={"client_event_id":client_event_id, "camera_id":camera_id,
              "recognition_context": recognition_context})

def submit(client, value=None):
    payload = value or event()
    if "client_event_id" not in payload:
        return client.post("/api/v1/inferences", headers=WORKER, json=payload)
    context = recognition(payload) if all(k in payload for k in ("timestamp", "plate", "confidence_ocr", "confidence_detection")) else None
    started = start_detection(client, payload["client_event_id"], payload.get("camera_id", "CAM-01"), context)
    if started.status_code != 201:
        return started
    body = {k:v for k,v in payload.items() if k not in {"client_event_id", "camera_id"}}
    body["detection_id"] = started.json()["detection_id"]
    return client.post("/api/v1/inferences", headers=WORKER, json=body)

def test_contract_idempotency_and_gate(system):
    payload = event(raw_ocr_text="kt 1234 us", detection_threshold=.25)
    first = submit(system, payload)
    assert first.status_code == 201, first.text
    data = first.json()
    assert set(data) == {"event", "log", "gate_open"}
    assert set(data["event"]) == {"id","plate","confidence_ocr","confidence_detection","timestamp","camera_id","snapshot_url","response_ms"}
    assert data["gate_open"] is True
    assert data["log"]["owner_name"] == "Owner"
    assert submit(system, payload).json() == data
    assert submit(system, {**payload,"plate":"KT 9999 AA"}).status_code == 409
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Inference)) == 1
        assert db.scalar(select(func.count()).select_from(AccessLog)) == 1
        assert db.scalar(select(func.count()).select_from(GateCommand)) == 1
        stored = db.scalar(select(Inference))
        assert stored.raw_ocr_text == "kt 1234 us"
        assert stored.detection_threshold == .25
    commands = system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json()
    command = commands[0]["id"]
    url = f"/api/v1/gate-commands/{command}/ack"
    assert system.post(url, headers=CONTROLLER, json={"status":"executed"}).status_code == 409
    assert system.post(url, headers=CONTROLLER, json={"status":"acknowledged"}).status_code == 200
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []
    assert system.post(url, headers=CONTROLLER, json={"status":"executed"}).status_code == 200
    assert system.post(url, headers=CONTROLLER, json={"status":"executed"}).status_code == 200
    assert system.post(url, headers=CONTROLLER, json={"status":"failed"}).status_code == 409

@pytest.mark.parametrize("plate,confidence,reason", [
    ("KT 9999 AA", .95, "PLATE_NOT_REGISTERED"),
    ("KT 1234 US", .69, "LOW_CONFIDENCE"),
    ("KT 1234 US", .95, "ENTRY_DISABLED"),
])
def test_rejections(system, plate, confidence, reason):
    if reason == "ENTRY_DISABLED":
        with SessionLocal() as db:
            db.scalar(select(Whitelist)).status = False
            db.commit()
    response = submit(system, event(plate=plate, confidence_ocr=confidence))
    assert response.status_code == 201, response.text
    assert response.json()["log"]["reason"] == reason
    assert response.json()["gate_open"] is False
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []

def test_security_and_errors(system):
    assert system.post("/api/v1/inferences", json=event()).status_code == 401
    assert system.post("/api/v1/inferences", headers=CONTROLLER, json={"detection_id":1, **event()}).status_code == 403
    assert system.get("/api/v1/gate-commands/pending", headers=WORKER).status_code == 403
    assert submit(system, event(camera_id="OTHER")).status_code == 403
    response = submit(system, event(plate="???"))
    assert response.status_code == 422
    assert set(response.json()) == {"error"}
    assert set(response.json()["error"]) == {"code","message","field"}
    assert submit(system, {"plate":"x"}).status_code == 400
    assert system.post("/api/v1/whitelist", headers={"Origin":"https://evil.example"}, json={"nomor_pelat":"KT 1 A","nama_pemilik":"X"}).status_code == 403
    system.post("/api/v1/auth/logout")
    assert system.get("/api/v1/logs").status_code == 401
    system.post("/api/v1/auth/login", json={"username":"operator-2","password":"test-password-123"})
    assert system.get("/api/v1/logs").status_code == 200
    assert system.post("/api/v1/whitelist", json={"nomor_pelat":"KT 1 A","nama_pemilik":"X"}).status_code == 403
    assert system.get("/api/v1/users").status_code == 403

def test_failure_and_timeout(system):
    started = start_detection(system, "timed-event")
    assert started.status_code == 201
    with SessionLocal() as db:
        db.scalar(select(Detection)).started_at = utcnow()-timedelta(seconds=10)
        db.commit()
    tick()
    failed = system.get("/api/v1/inference-failures").json()
    assert failed[0]["failure_type"] == "WORKER_TIMEOUT"
    assert submit(system, event(client_event_id="timed-event")).status_code == 409
    assert system.get("/api/v1/gate-commands/pending", headers=CONTROLLER).json() == []
    system.post("/api/v1/devices/worker-01/heartbeat", headers=WORKER)
    health = system.get("/api/v1/devices/health").json()
    assert next(d for d in health if d["device_id"]=="worker-01")["status"] == "online"
    with SessionLocal() as db:
        db.get(Device,"worker-01").last_heartbeat = utcnow()-timedelta(seconds=31)
        db.commit()
    tick()
    assert next(d for d in system.get("/api/v1/devices/health").json() if d["device_id"]=="worker-01")["status"] == "disconnected"
    assert system.get("/health/live").json() == {"status":"ok"}
    assert system.get("/health/ready").json() == {"status":"ok"}

def test_failure_retry(system):
    started = start_detection(system, "failure")
    payload = {"detection_id":started.json()["detection_id"], "failure_type":"OCR_FAILED",
               "detection_status":"detected","ocr_status":"failed","timestamp":utcnow().replace(tzinfo=timezone.utc).isoformat()}
    a = system.post("/api/v1/inference-failures", headers=WORKER, json=payload)
    assert a.status_code == 201, a.text
    assert system.post("/api/v1/inference-failures", headers=WORKER, json=payload).json() == a.json()
    assert submit(system, event(client_event_id="failure")).status_code == 409

def test_snapshots_and_retention(system):
    image = io.BytesIO()
    Image.new("RGB",(20,20)).save(image,"JPEG")
    payload = event()
    started = start_detection(system, payload["client_event_id"], recognition_context=recognition(payload))
    detection_id = started.json()["detection_id"]
    result = system.post(f"/api/v1/detections/{detection_id}/snapshot", headers={**WORKER,"Content-Type":"image/jpeg"}, content=image.getvalue())
    assert result.status_code == 201, result.text
    snapshot_id = result.json()["snapshot_id"]
    url = result.json()["snapshot_url"]
    assert system.get(url).status_code == 200
    response = submit(system, payload)
    assert response.status_code == 201
    with SessionLocal() as db:
        db.scalar(select(Snapshot)).expires_at = utcnow()-timedelta(seconds=1)
        db.commit()
    cleanup()
    assert system.get(url).status_code == 410
    assert system.get("/api/v1/logs").json()["total"] == 1
    with SessionLocal() as db:
        db.scalar(select(Inference)).received_at = utcnow()-timedelta(days=731)
        db.commit()
    cleanup()
    assert system.get("/api/v1/logs").json()["total"] == 0
    assert system.get("/api/v1/whitelist").json()["total"] == 1

def test_whitelist_logs_stats_csv(system):
    assert system.get("/api/v1/inferences/latest").status_code == 204
    assert system.post("/api/v1/whitelist", json={"nomor_pelat":" kt  1234 us ","nama_pemilik":"Other"}).status_code == 409
    assert system.post("/api/v1/whitelist", json={"nomor_pelat":"KT1234US","nama_pemilik":"Other"}).status_code == 409
    entry = system.get("/api/v1/whitelist").json()["items"][0]
    assert system.patch(f"/api/v1/whitelist/{entry['id']}", json={"catatan":"updated"}).status_code == 200
    assert submit(system).status_code == 201
    response = system.get("/api/v1/logs", params={"q":"Owner","page_size":1})
    assert response.json()["total"] == 1
    assert system.get("/api/v1/logs/export.csv").status_code == 200
    assert "Owner" in system.get("/api/v1/logs/export.csv").text
    stats = system.get("/api/v1/stats/daily")
    assert stats.status_code == 200, stats.text
    assert stats.json()["accepted"] == 1
    assert system.get("/api/v1/logs/999999").status_code == 404
    assert system.delete(f"/api/v1/whitelist/{entry['id']}").status_code == 204
    restore = {k:entry[k] for k in ("id","nomor_pelat","nama_pemilik","status","catatan")}
    assert system.post("/api/v1/whitelist",json=restore).status_code == 201

def test_plate_key_matches_spacing_variants(system):
    response = submit(system, event(plate="KT1234US", raw_ocr_text="KT 1234 US"))
    assert response.status_code == 201, response.text
    assert response.json()["log"]["reason"] == "WHITELIST_MATCH"
    with SessionLocal() as db:
        stored = db.scalar(select(Inference))
        assert stored.plate == "KT1234US"
        assert stored.plate_key == "KT1234US"
        assert stored.raw_ocr_text == "KT 1234 US"

def test_expired_and_historical_commands(system):
    assert submit(system, event(timestamp=(utcnow()-timedelta(minutes=1)).replace(tzinfo=timezone.utc).isoformat())).status_code == 201
    assert system.get("/api/v1/gate-commands/pending",headers=CONTROLLER).json() == []
    assert submit(system, event()).status_code == 201
    with SessionLocal() as db:
        db.scalar(select(GateCommand)).expires_at = utcnow()-timedelta(seconds=1)
        db.commit()
    tick()
    assert system.get("/api/v1/gate-commands/pending",headers=CONTROLLER).json() == []
    assert system.get("/api/v1/gate-commands").json()[0]["status"] == "expired"

def test_persistence_new_client(system):
    assert submit(system).status_code == 201
    from app.main import app
    from fastapi.testclient import TestClient
    with TestClient(app, headers={"Origin":"http://localhost:5173"}) as restarted:
        restarted.post("/api/v1/auth/login",json={"username":"admin","password":"test-password-123"})
        assert restarted.get("/api/v1/logs").json()["total"] == 1
