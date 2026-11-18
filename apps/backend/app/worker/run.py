import argparse
import logging
import threading
import time
from datetime import datetime, timezone

from pydantic import ValidationError
from app.schemas.requests import CrossingConfig
from app.worker.adapters import SimulatedAdapter, YoloPaddleAdapter, InferenceSetupError
from app.worker.burst import usable_candidates
from app.worker.capture import LatestFrame
from app.worker.publisher import Publisher
from app.worker.settings import WorkerSettings
from app.worker.vehicle_flow import VehicleFlow

log = logging.getLogger("alpr.worker")


UNCONFIRMED_REASONS = {"no_acceptable_candidate", "ambiguous_plate", "insufficient_confirmation"}


def publish_passage(outcome, publisher, model_version, camera_id, *, simulated=False):
    """Publish one crossing as a passage: start it, upload its snapshot, then close it.

    Returns the confirmed plate, or None for a recognition failure."""
    readings = usable_candidates(outcome.readings)
    context = {
        "track_id": str(outcome.track_id), "vehicle_class": outcome.class_name,
        "source": "simulated" if simulated else "real",
        "selected_frame_id": outcome.winner.timestamp.isoformat() if outcome.winner else None,
        "readings": [{"frame_id": c.timestamp.isoformat(), "timestamp": c.timestamp.isoformat(),
                      "plate": c.plate, "confidence_ocr": c.observation["confidence_ocr"],
                      "confidence_detection": c.observation["confidence_detection"]} for c in readings],
        "unconfirmed_reason": outcome.issue if outcome.issue in UNCONFIRMED_REASONS else None,
    }
    started = publisher.request("POST", "passages", json={
        "client_passage_id": outcome.client_passage_id, "camera_id": camera_id,
        "crossed_at": outcome.crossed_at.isoformat()})
    passage_id = started["passage_id"]
    if outcome.evidence:
        publisher.request("POST", f"passages/{passage_id}/snapshot", content=outcome.evidence,
                          headers={"Content-Type": "image/jpeg"})
    if outcome.winner is None:
        failure = outcome.issue if outcome.issue in {"DETECTION_FAILED", "OCR_FAILED"} else "INVALID_RESULT"
        publisher.request("POST", f"passages/{passage_id}/recognition-failure", json={
            "failure_type": failure, "recognition_context": context})
        return None
    observation = outcome.winner.observation
    publisher.request("POST", f"passages/{passage_id}/confirmed-plate", json={
        "plate": outcome.winner.plate, "raw_ocr_text": observation["raw_ocr_text"],
        "confidence_ocr": observation["confidence_ocr"],
        "confidence_detection": observation["confidence_detection"],
        "model_version": model_version, "recognition_context": context})
    return outcome.winner.plate


def main():
    settings = WorkerSettings()
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", choices=["simulated", "real"], default="simulated")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--plate", default="KT 1234 US")
    parser.add_argument("--confidence", type=float, default=.95)
    parser.add_argument("--failure", choices=["DETECTION_FAILED", "OCR_FAILED"])
    args = parser.parse_args()
    if args.failure and args.adapter != "simulated":
        parser.error("--failure is only available with the simulated adapter")
    if not settings.worker_api_key:
        parser.error("WORKER_API_KEY is required")
    base = settings.api_base_url
    key = settings.worker_api_key
    device = settings.worker_device_id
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
            while not stop.wait(settings.worker_heartbeat_interval_seconds):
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
        if args.adapter == "simulated":
            adapter = SimulatedAdapter(args.plate, args.confidence, settings.plate_detection_confidence_threshold)
        else:
            adapter = YoloPaddleAdapter(settings)
            if not settings.cctv_source or "camera-host" in settings.cctv_source:
                raise InferenceSetupError("CAMERA_CONFIG_MISSING")
            capture = LatestFrame(settings.cctv_source)
            runtime[0] = {**runtime[0], "torch_gpu": True, "paddle_gpu": True}
        flow = VehicleFlow(geometry.line, geometry.direction)
        sample_interval = settings.frame_sample_interval_seconds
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
                    publish_passage(outcome, publisher, adapter.version, camera, simulated=not capture)
                    if args.once:
                        return 0
            except Exception:
                log.warning("Passage processing failed; check runtime status and passage timeout")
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
