import argparse
import logging
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError
from app.schemas.requests import CrossingConfig
from app.worker.adapters import SimulatedAdapter, YoloPaddleAdapter, InferenceSetupError
from app.worker.burst import usable_candidates
from app.worker.capture import LatestFrame
from app.worker.publisher import Publisher
from app.worker.vehicle_flow import VehicleFlow

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND.parent.parent if BACKEND.parent.name == "apps" else BACKEND
log = logging.getLogger("alpr.worker")


def local_path(value):
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def publish_vehicle(outcome, publisher, model_version, camera_id, *, simulated=False):
    readings = usable_candidates(outcome.readings)
    context = {
        "track_id": str(outcome.track_id), "vehicle_class": outcome.class_name,
        "source": "simulated" if simulated else "real",
        "triggered_at": outcome.crossed_at.isoformat(),
        "selected_frame_id": outcome.winner.timestamp.isoformat() if outcome.winner else None,
        "readings": [{"frame_id": c.timestamp.isoformat(), "timestamp": c.timestamp.isoformat(),
                      "plate": c.plate, "confidence_ocr": c.observation["confidence_ocr"],
                      "confidence_detection": c.observation["confidence_detection"]} for c in readings],
    }
    started = publisher.request("POST", "detections/start", json={
        "client_event_id": outcome.event_id, "camera_id": camera_id, "recognition_context": context})
    detection_id = started["detection_id"]
    if outcome.evidence:
        publisher.request("POST", f"detections/{detection_id}/snapshot", content=outcome.evidence,
                          headers={"Content-Type": "image/jpeg"})
    timestamp = outcome.winner.timestamp if outcome.winner else outcome.crossed_at
    common = {"detection_id": detection_id, "timestamp": timestamp.isoformat(),
              "response_ms": max(0, round((datetime.now(timezone.utc) - timestamp).total_seconds() * 1000))}
    if outcome.winner is None:
        failure = outcome.issue if outcome.issue in {"DETECTION_FAILED", "OCR_FAILED"} else "INVALID_RESULT"
        publisher.request("POST", "inference-failures", json={**common,
            "failure_type": failure, "detection_status": "vehicle_crossed",
            "ocr_status": outcome.issue or "unreadable"})
        return None
    observation = outcome.winner.observation
    publisher.request("POST", "inferences", json={**common,
        "plate": outcome.winner.plate, "confidence_ocr": observation["confidence_ocr"],
        "confidence_detection": observation["confidence_detection"],
        "raw_ocr_text": observation["raw_ocr_text"], "detection_threshold": observation["detection_threshold"],
        "model_version": model_version})
    return outcome.winner.plate


def main():
    load_dotenv(BACKEND / ".env")
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", choices=["simulated", "real"], default="simulated")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--plate", default="KT 1234 US")
    parser.add_argument("--confidence", type=float, default=.95)
    parser.add_argument("--failure", choices=["DETECTION_FAILED", "OCR_FAILED"])
    args = parser.parse_args()
    if args.failure and args.adapter != "simulated":
        parser.error("--failure is only available with the simulated adapter")
    if not os.getenv("WORKER_API_KEY"):
        parser.error("WORKER_API_KEY is required")
    base = os.getenv("API_BASE_URL", "http://127.0.0.1:8000/api/v1")
    key = os.environ["WORKER_API_KEY"]
    device = os.getenv("WORKER_DEVICE_ID", "worker-01")
    publisher = Publisher(base, key)
    stop = threading.Event()
    runtime = [{"state": "starting", "code": "STARTING", "camera_state": "waiting",
                "torch_gpu": False, "paddle_gpu": False}]

    def report(state, code, **changes):
        runtime[0] = {**runtime[0], **changes, "state": state, "code": code}
        publisher.request("POST", f"devices/{device}/heartbeat", json={"runtime": runtime[0]})

    def heartbeat():
        client = Publisher(base, key)
        try:
            while not stop.wait(int(os.getenv("WORKER_HEARTBEAT_INTERVAL_SECONDS", "10"))):
                try:
                    client.request("POST", f"devices/{device}/heartbeat", json={"runtime": runtime[0]})
                except Exception:
                    log.warning("Worker heartbeat delivery failed")
        finally:
            client.close()

    thread = threading.Thread(target=heartbeat, daemon=True)
    capture = None
    exit_code = 0
    try:
        report("starting", "STARTING")
        thread.start()
        config = publisher.request("GET", "worker/config")
        camera = config["camera_id"]
        crossing = config.get("crossing")
        if args.adapter == "simulated" and crossing is None:
            crossing = {"line": [[.5, 0], [.5, 1]], "direction": "positive_to_negative"}
        try:
            geometry = CrossingConfig.model_validate(crossing)
        except ValidationError as exc:
            raise InferenceSetupError("CAMERA_CONFIG_MISSING") from exc
        threshold = float(os.getenv("PLATE_DETECTION_CONFIDENCE_THRESHOLD", ".25"))
        if args.adapter == "simulated":
            adapter = SimulatedAdapter(args.plate, args.confidence, threshold)
        else:
            adapter = YoloPaddleAdapter(
                local_path(os.getenv("VEHICLE_WEIGHTS")), local_path(os.getenv("PLATE_WEIGHTS")),
                os.getenv("MODEL_VERSION"), float(os.getenv("VEHICLE_DETECTION_CONFIDENCE_THRESHOLD", ".25")),
                threshold, float(os.getenv("OCR_RECOGNITION_THRESHOLD", "0")),
                ocr_det_dir=local_path(os.getenv("PADDLE_DET_MODEL_DIR")),
                ocr_rec_dir=local_path(os.getenv("PADDLE_REC_MODEL_DIR")),
                ocr_det_name=os.getenv("PADDLE_DET_MODEL_NAME", "PP-OCRv5_mobile_det"),
                ocr_rec_name=os.getenv("PADDLE_REC_MODEL_NAME", "en_PP-OCRv5_mobile_rec"),
                plate_class_names=os.getenv("PLATE_CLASS_NAMES", "plate,licenseplate,licenceplate,numberplate,plat,pelat").split(","))
            if not os.getenv("CCTV_SOURCE") or "camera-host" in os.environ["CCTV_SOURCE"]:
                raise InferenceSetupError("CAMERA_CONFIG_MISSING")
            capture = LatestFrame(os.environ["CCTV_SOURCE"])
            runtime[0] = {**runtime[0], "torch_gpu": True, "paddle_gpu": True}
        flow = VehicleFlow(geometry.line, geometry.direction)
        sample_interval = max(.05, float(os.getenv("FRAME_SAMPLE_INTERVAL_SECONDS", ".1")))
        last_sample = 0.0
        last_capture = time.monotonic()
        simulated_step = 0
        while not stop.is_set():
            if capture:
                item = capture.take()
            else:
                step = simulated_step % 20
                item = (datetime.now(timezone.utc), {"x": .3 + .1 * step} if step < 6 else None)
                simulated_step += 1
                time.sleep(.2)
            if item is None:
                if time.monotonic() - last_capture > 3 and runtime[0]["code"] != "CAMERA_DISCONNECTED":
                    report("degraded", "CAMERA_DISCONNECTED", camera_state="disconnected")
                stop.wait(.02)
                continue
            captured, frame = item
            age = (datetime.now(timezone.utc) - captured).total_seconds()
            if age < 0 or age > 1:
                continue
            last_capture = time.monotonic()
            runtime[0] = {**runtime[0], "last_frame_at": captured.isoformat()}
            if time.monotonic() - last_sample < sample_interval:
                continue
            last_sample = time.monotonic()
            try:
                detections = adapter.detect_vehicles(frame)
                def observe(detection):
                    observation = adapter.infer(frame, vehicle_box=detection.bbox)
                    return {"failure_type": args.failure, "image": observation.get("image")} if args.failure else observation
                size = (frame.shape[1], frame.shape[0]) if capture else (640, 360)
                outcomes = flow.process_frame(captured, size, detections, observe)
                if runtime[0]["state"] != "ready":
                    report("ready", "SIMULATED" if not capture else "READY",
                           camera_state="simulated" if not capture else "streaming")
                for outcome in outcomes:
                    publish_vehicle(outcome, publisher, adapter.version, camera, simulated=not capture)
                    if args.once:
                        return 0
            except Exception:
                log.warning("Passage processing failed; check runtime status and detection timeout")
                if runtime[0]["code"] != "INFERENCE_FAILED":
                    report("degraded", "INFERENCE_FAILED")
    except InferenceSetupError as exc:
        report("blocked", exc.code)
        log.error("Worker startup blocked: %s", exc.code)
        exit_code = 2
    finally:
        stop.set()
        if capture:
            capture.close()
        if thread.is_alive():
            thread.join(timeout=15)
        if runtime[0]["state"] != "blocked":
            try:
                report("stopped", "STOPPED")
            except Exception:
                log.warning("Worker shutdown status delivery failed")
        publisher.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
