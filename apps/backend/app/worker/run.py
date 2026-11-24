import argparse
import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pydantic import ValidationError
from app.schemas.requests import CrossingConfig
from app.worker.annotate import AnnotatedView, LiveFrameSender, annotate
from app.worker.adapters import SimulatedAdapter, SimulatedCamera, YoloPaddleAdapter, InferenceSetupError
from app.worker.burst import usable_candidates
from app.worker.capture import Frame, LatestFrame
from app.worker.publisher import Publisher
from app.worker.settings import WorkerSettings
from app.worker.vehicle_flow import VehicleFlow

log = logging.getLogger("alpr.worker")


UNCONFIRMED_REASONS = {"no_acceptable_candidate", "ambiguous_plate", "insufficient_confirmation"}


class CameraTracking:
    """Finds the vehicles in a camera's frames and follows each one to the approach line.

    Frames closer together than the sample interval are skipped. Tracking starts afresh with each
    play of the source, so a vehicle at the end of a file is never joined to one at its start."""

    def __init__(self, detect_vehicles, read_plates, crossing: CrossingConfig, settings: WorkerSettings):
        self.detect_vehicles = detect_vehicles
        self.read_plates = read_plates
        self.crossing = crossing
        self.start_track_confidence = settings.vehicle_detection_confidence_threshold
        self.sample_interval = timedelta(seconds=settings.frame_sample_interval_seconds)
        self.play = None
        self.last_sample = None
        # Each track's latest plate reading, for the annotated view.
        self.readings = {}

    def process(self, frame: Frame):
        """Return the crossings completed in this frame."""
        if frame.play != self.play:
            self.flow = VehicleFlow(self.crossing.line, self.crossing.direction,
                                    start_track_confidence=self.start_track_confidence)
            self.play = frame.play
            self.readings = {}
        elif frame.captured_at - self.last_sample < self.sample_interval:
            return []
        self.last_sample = frame.captured_at
        image = frame.image
        # A simulated frame carries only a vehicle position on a 640x360 view.
        size = (image.shape[1], image.shape[0]) if hasattr(image, "shape") else (640, 360)
        read = []

        def read_plates(detections):
            boxes = [d.bbox for d in detections]
            readings = self.read_plates(image, boxes)
            read.extend(zip(boxes, readings))
            return readings

        outcomes = self.flow.process_frame(frame.captured_at, size, self.detect_vehicles(image), read_plates)
        track_ids = {track.bbox: track.id for track in self.flow.tracks.values()}
        self.readings.update((track_ids[box], reading) for box, reading in read if box in track_ids)
        return outcomes


class ConfigWatch:
    """Reads the worker config every 2 s, off the inference loop, so a camera source chosen on the dashboard
    or a newly drawn approach line reaches the running worker without reloading its models."""
    interval = 2

    def __init__(self, base_url, key, config):
        self.config = config
        self.client = Publisher(base_url, key)
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        failing = False
        while not self.stopped.wait(self.interval):
            try:
                self.config = self.client.request("GET", "worker/config")
                failing = False
            except Exception:
                # The worker keeps reading its current camera source until the API answers again.
                if not failing:
                    log.warning("Worker config read failed")
                failing = True

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=10)
        self.client.close()


def publish_passage(outcome, publisher, model_version, camera_id, *, simulated=False, camera_source=None):
    """Publish one crossing as a passage: start it, upload its snapshot, then close it.

    Returns the confirmed plate, or None for a recognition failure."""
    readings = usable_candidates(outcome.readings)
    context = {
        "track_id": str(outcome.track_id), "vehicle_class": outcome.class_name,
        "source": "simulated" if simulated else "real", "camera_source": camera_source,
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
    if outcome.snapshot:
        publisher.request("POST", f"passages/{passage_id}/snapshot", content=outcome.snapshot(),
                          headers={"Content-Type": "image/jpeg"})
    if outcome.winner is None:
        failure = "NO_PLATE_FOUND" if outcome.issue == "NO_PLATE_FOUND" else "PLATE_UNREADABLE"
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
    parser.add_argument("--failure", choices=["NO_PLATE_FOUND", "PLATE_UNREADABLE"])
    parser.add_argument("--play-once", action="store_true",
                        help="stop after the video file has played once, so a scored run is one play of the clip")
    parser.add_argument("--show", action="store_true",
                        help="show the camera with the approach line, vehicle and plate boxes in a window")
    parser.add_argument("--record", type=Path, metavar="FILE",
                        help="write the annotated frames the worker processed to this video file")
    args = parser.parse_args()
    if (args.show or args.record) and args.adapter != "real":
        parser.error("--show and --record need the real adapter")
    if args.failure and args.adapter != "simulated":
        parser.error("--failure is only available with the simulated adapter")
    if args.play_once and (args.adapter != "real" or not Path(settings.cctv_source).is_file()):
        parser.error("--play-once needs the real adapter and a video file as CCTV_SOURCE")
    if not settings.worker_api_key:
        parser.error("WORKER_API_KEY is required")
    base = settings.api_base_url
    key = settings.worker_api_key
    device = settings.worker_device_id
    publisher = Publisher(base, key)
    simulated = args.adapter == "simulated"
    stop = threading.Event()
    runtime = [{"state": "starting", "code": "STARTING", "camera_state": "waiting",
                "torch_gpu": False, "paddle_gpu": False}]

    def chosen_source(config):
        # A scored run is one play of the clip, whichever camera source the dashboard has chosen.
        return "clip" if args.play_once else config["camera_source"]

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
    capture = watch = None
    view = AnnotatedView(args.show, args.record) if args.show or args.record else None
    # The dashboard's live view shows the real camera only; the simulated worker has no picture.
    live = None if simulated else LiveFrameSender(base, key)
    exit_code = 0
    try:
        report("starting", "STARTING")
        thread.start()
        config = publisher.request("GET", "worker/config")
        camera = config["camera_id"]
        # The simulated vehicle crosses the middle of its own view; the camera's calibrated approach
        # line belongs to the real scene, and the simulated vehicle might never cross it.
        crossing = SimulatedCamera.crossing if simulated else config["crossings"][chosen_source(config)]
        try:
            geometry = CrossingConfig.model_validate(crossing)
        except ValidationError as exc:
            raise InferenceSetupError("CAMERA_CONFIG_MISSING") from exc
        # "camera-host" is the placeholder host of the example configuration, not a camera.
        camera_sources = {name: source for name, source in
                          (("clip", settings.cctv_source), ("nvr", settings.nvr_source),
                           ("webcam", settings.webcam_source))
                          if source and "camera-host" not in source}
        camera_source = None
        if simulated:
            adapter = SimulatedAdapter(args.plate, args.confidence, settings.plate_detection_confidence_threshold)
            capture = SimulatedCamera()
        else:
            adapter = YoloPaddleAdapter(settings)
            if not camera_sources:
                raise InferenceSetupError("CAMERA_CONFIG_MISSING")
            adapter.warm_up()
            runtime[0] = {**runtime[0], "torch_gpu": True, "paddle_gpu": True,
                          "camera_sources": sorted(camera_sources)}
            if not args.play_once:
                watch = ConfigWatch(base, key, config)
        if args.failure:
            def read_plates(image, vehicle_boxes):
                return [{"failure_type": args.failure, "snapshot": reading["snapshot"]}
                        for reading in adapter.read_plates(image, vehicle_boxes)]
        else:
            read_plates = adapter.read_plates
        tracking = CameraTracking(adapter.detect_vehicles, read_plates, geometry, settings)

        def open_camera(config):
            """Start reading the camera source the config names, with its approach line.

            Returns the capture, or None when that source is not configured on this worker."""
            nonlocal geometry, tracking, camera_source
            camera_source = chosen_source(config)
            try:
                geometry = CrossingConfig.model_validate(config["crossings"][camera_source])
            except ValidationError:
                geometry = None
            if geometry is None or camera_source not in camera_sources:
                report("degraded", "CAMERA_CONFIG_MISSING", camera_state="disconnected",
                       camera_source=camera_source)
                return None
            # Tracks from the previous source must not carry over into the new view.
            tracking = CameraTracking(adapter.detect_vehicles, read_plates, geometry, settings)
            # Reported at once, so the dashboard shows the switch without waiting for the next heartbeat.
            report(runtime[0]["state"], runtime[0]["code"], camera_source=camera_source, camera_state="waiting")
            return LatestFrame(camera_sources[camera_source], plays=1 if args.play_once else None)

        if not simulated:
            capture = open_camera(config)
        last_capture = time.monotonic()
        while not stop.is_set():
            if watch and watch.config != config:
                config = watch.config
                if capture:
                    capture.close()
                capture = open_camera(config)
                last_capture = time.monotonic()
                log.info("Camera source is now %s", camera_source)
            if capture is None:
                stop.wait(.2)
                continue
            # Checked before taking a frame, so the play's last frame is still processed.
            played = args.play_once and capture.finished.is_set()
            frame = capture.take()
            if frame is None and played:
                return 0
            if frame is None:
                if time.monotonic() - last_capture > 3 and runtime[0]["code"] != "CAMERA_DISCONNECTED":
                    report("degraded", "CAMERA_DISCONNECTED", camera_state="disconnected")
                stop.wait(.02)
                continue
            age = (datetime.now(timezone.utc) - frame.captured_at).total_seconds()
            if age < 0 or age > 1:
                continue
            last_capture = time.monotonic()
            runtime[0] = {**runtime[0], "last_frame_at": frame.captured_at.isoformat()}
            try:
                outcomes = tracking.process(frame)
                if (view or live) and tracking.last_sample == frame.captured_at:
                    annotated = annotate(frame.image, geometry, tracking.flow.tracks.values(), tracking.readings)
                    if live:
                        live.update(annotated)
                    if view:
                        view.update(annotated)
                        if view.closed:
                            return 0
                if runtime[0]["state"] != "ready" or runtime[0]["camera_state"] == "waiting":
                    report("ready", "SIMULATED" if simulated else "READY",
                           camera_state="simulated" if simulated else "streaming")
                for outcome in outcomes:
                    publish_passage(outcome, publisher, adapter.version, camera, simulated=simulated,
                                    camera_source=camera_source)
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
        if watch:
            watch.close()
        if capture:
            capture.close()
        if view:
            view.close()
        if live:
            live.close()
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
