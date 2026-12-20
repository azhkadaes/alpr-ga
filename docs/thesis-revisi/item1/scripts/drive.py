"""Drives the running API the way the inference worker would, for the item 1 thesis screenshots.

No models run: passages, snapshots and the live frame go through the worker API with the worker's own
device key, so the backend decides every passage itself (services/passages.py, decide_access).

    live      heartbeat as a ready worker and send the live frame until stopped
    uat       whitelist B 1020 ZFN (active) and B 1134 RFW (inactive), then publish the three UAT crossings
    evidence  publish one passage for each remaining outcome the backend can produce

Run from apps/backend with PYTHONPATH=. and the variables of env.sh. libfaketime breaks time.sleep here,
so this script adds the shared clock offset (ITEM1_OFFSET) to its own timestamps instead.
"""
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx

REPO = Path(os.environ["REPO"])
SCRATCH = Path(os.environ["ITEM1_SCRATCH"])
API = os.environ["API_BASE_URL"]
ORIGIN = f"http://127.0.0.1:{os.environ['FRONTEND_PORT']}"
FRAMES = REPO / "presentation/deck/img"
MODEL_VERSION = "vehicle=yolo11m_dataset_archive-8@881ca04+plate=lp-yolov11s@251a30d+ocr=ppocrv5-mobile-en"

worker = httpx.Client(base_url=API + "/", headers={"X-Device-Key": (SCRATCH / "worker.key").read_text().strip()}, timeout=5)


def account(username, password_file):
    client = httpx.Client(base_url=API + "/", headers={"Origin": ORIGIN}, timeout=5)
    client.post("auth/login", json={"username": username, "password": (SCRATCH / password_file).read_text().strip()}).raise_for_status()
    return client


OFFSET = timedelta(seconds=int(os.environ["ITEM1_OFFSET"]))


def now():
    """The API's clock: the real time shifted to the UAT day."""
    return datetime.now(timezone.utc) + OFFSET


def check(response):
    if response.status_code >= 400:
        raise SystemExit(f"{response.request.method} {response.request.url} -> {response.status_code} {response.text}")
    return response.json() if response.content else None


def jpeg(name):
    return (FRAMES / name).read_bytes()


def live_frame():
    """The second passage of the phone test clip (B 1639 TAD, clip-2 at 3.8 s), drawn on by the worker's own annotate().

    The approach line is the calibration in WINDOWS_RUNBOOK.md for this clip. No detector runs here, so the car's
    box was measured by hand on the frame.
    """
    import cv2
    import numpy as np
    from app.schemas.requests import CrossingConfig
    from app.worker.annotate import annotate
    frame = REPO / "docs/thesis-revisi/item10/frames/phone-passage-2.jpg"
    image = cv2.imdecode(np.frombuffer(frame.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    crossing = CrossingConfig(line=((0.20, 0.57), (0.90, 0.57)), direction="negative_to_positive")
    tracks = [SimpleNamespace(id=9, missed=False, emitted=True, bbox=(318, 122, 825, 550), class_name="mobil", confidence=.89)]
    readings = {9: {"plate": "B 1639 TAD"}}
    ok, data = cv2.imencode(".jpg", annotate(image, crossing, tracks, readings), [cv2.IMWRITE_JPEG_QUALITY, 90])
    return data.tobytes()


def live():
    frame = live_frame()
    runtime = {"state": "ready", "code": "READY", "camera_state": "streaming", "torch_gpu": True, "paddle_gpu": True,
               "camera_source": "clip", "camera_sources": ["clip"]}
    beat = 0.0
    while True:
        if time.monotonic() - beat > 5:
            runtime["last_frame_at"] = now().isoformat()
            check(worker.post("devices/worker-01/heartbeat", json={"runtime": runtime}))
            beat = time.monotonic()
        worker.put("worker/live-frame", content=frame, headers={"Content-Type": "image/jpeg"})
        time.sleep(.4)


def context(track, plate=None, confidence=.95, frames=3, **extra):
    stamp = now().isoformat()
    readings = [{"frame_id": f"f{track}-{i}", "timestamp": stamp, "plate": plate, "confidence_ocr": confidence,
                 "confidence_detection": .8} for i in range(frames)] if plate else []
    return {"track_id": str(track), "vehicle_class": "mobil", "source": "real", "camera_source": "clip",
            "selected_frame_id": f"f{track}-0" if plate else None, "readings": readings, **extra}


def start(client_id, crossed_at, snapshot):
    passage = check(worker.post("passages", json={"client_passage_id": client_id, "camera_id": "CAM-01",
                                                  "crossed_at": crossed_at.isoformat()}))
    if snapshot:
        check(worker.post(f"passages/{passage['passage_id']}/snapshot", content=jpeg(snapshot),
                          headers={"Content-Type": "image/jpeg"}))
    return passage["passage_id"]


def decided(officer, client_id, track, plate, snapshot, latency_ms, ocr, detection, crossed_ago=0.0):
    """One confidently read passage; the officer's dashboard call ends its passage latency at latency_ms."""
    crossed_at = now() - timedelta(seconds=crossed_ago)
    passage_id = start(client_id, crossed_at, snapshot)
    outcome = check(worker.post(f"passages/{passage_id}/confirmed-plate", json={
        "plate": plate, "raw_ocr_text": plate, "confidence_ocr": ocr, "confidence_detection": detection,
        "model_version": MODEL_VERSION, "recognition_context": context(track, plate, ocr)}))
    # The API stamps displayed_at about 8 ms after the call leaves (measured on this container).
    wait = (crossed_at + timedelta(milliseconds=latency_ms - 8) - now()).total_seconds()
    time.sleep(max(0, wait))
    if outcome["decision"]:
        check(officer.post(f"passages/{passage_id}/displayed"))
    print(plate, outcome)
    return passage_id


def add_entry(admin, plate, owner, active, note):
    response = admin.post("whitelist", json={"nomor_pelat": plate, "nama_pemilik": owner, "status": active, "catatan": note})
    if response.status_code == 409:
        return None
    return check(response)


def uat():
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    add_entry(admin, "B 1020 ZFN", "Rizky Pratama", True, "Kendaraan uji UAT-01")
    add_entry(admin, "B 1134 RFW", "Hendra Wijaya", False, "Kendaraan uji UAT-03, akses dinonaktifkan")
    # Crossings 3.5 s and 9.9 s apart, as in the scored test clip (t = 0.6, 4.1 and 14.0 s).
    decided(officer, "uat-1", 12, "B 1020 ZFN", "frame-B1020ZFN.jpg", 334, .970, .796)
    time.sleep(3.5)
    decided(officer, "uat-2", 17, "B 2082 TKE", "frame-B2082TKE.jpg", 856, .962, .812)
    time.sleep(9.9)
    decided(officer, "uat-3", 23, "B 1134 RFW", "frame-B1134RFW.jpg", 591, .948, .781)


def evidence():
    admin, officer = account("admin", "admin.pw"), account("petugas", "officer.pw")
    # A soft-deleted entry: the plate was registered once, so its key matches only a deleted row.
    entry = add_entry(admin, "KT 1847 AB", "Yusuf Ramadhan", True, "Kontrak berakhir")
    if entry:
        check(admin.delete(f"whitelist/{entry['id']}"))
    add_entry(admin, "KT 1621 DA", "Dimas Prasetyo", True, "Operasional Biro Umum")
    decided(officer, "ev-deleted", 31, "KT 1847 AB", "frame-B2082TKE.jpg", 512, .951, .804)
    time.sleep(2)
    # Read below the OCR confidence threshold (0.70): a recognition failure, no access decision.
    decided(officer, "ev-low", 34, "KT 1532 HD", "frame-B1134RFW.jpg", 0, .55, .742)
    time.sleep(2)
    # Accepted, but crossed 14 s before the decision: older than gate_command_ttl_seconds (10 s), so no gate command.
    decided(officer, "ev-stale", 38, "KT 1621 DA", "frame-B1020ZFN.jpg", 14_420, .957, .821, crossed_ago=14)
    time.sleep(2)
    passage_id = start("ev-noplate", now(), "frame-B2082TKE.jpg")
    print("no plate", check(worker.post(f"passages/{passage_id}/recognition-failure", json={
        "failure_type": "NO_PLATE_FOUND", "recognition_context": context(41, unconfirmed_reason=None)})))
    time.sleep(2)
    # Never closed by the worker: the API's maintenance tick expires it after passage_timeout_seconds (5 s).
    start("ev-timeout", now(), "frame-B1134RFW.jpg")
    time.sleep(7)


if __name__ == "__main__":
    {"live": live, "uat": uat, "evidence": evidence}[sys.argv[1]]()
