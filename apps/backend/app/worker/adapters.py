import io
import os
os.environ.setdefault("FLAGS_allocator_strategy", "auto_growth")
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from functools import partial
from typing import Callable, TypedDict
from PIL import Image, ImageDraw
from app.worker.capture import Frame
from app.worker.vehicle_flow import CONTINUE_TRACK_CONFIDENCE, VehicleDetection
from app.worker.ocr_text import select_plate_text
from app.worker.settings import WorkerSettings

class PlateReading(TypedDict):
    plate: str
    raw_ocr_text: str
    confidence_ocr: float
    confidence_detection: float
    detection_threshold: float
    snapshot: Callable[[], bytes]
    sharpness: float
    plate_width: int
    plate_height: int
    crop_clipped: bool
    plate_box: tuple[int, int, int, int]

class SimulatedAdapter:
    version = "simulated-v1"
    def __init__(self, plate, confidence, detection_threshold):
        self.plate, self.confidence, self.detection_threshold = plate, confidence, detection_threshold
    def detect_vehicles(self, frame):
        if not frame:
            return []
        x = 640 * frame["x"]
        return [VehicleDetection((x - 112, 80, x + 112, 300), "truk", .98)]
    def read_plates(self, frame, vehicle_boxes):
        return [self.read_plate() for _ in vehicle_boxes]
    def read_plate(self):
        image = Image.new("RGB", (640, 360), "#18212d")
        ImageDraw.Draw(image).text((30, 160), "SIMULATED ALPR: " + self.plate, fill="white")
        output = io.BytesIO()
        image.save(output, "JPEG")
        return {"plate": self.plate, "raw_ocr_text": self.plate, "confidence_ocr": self.confidence,
                "confidence_detection": .98, "detection_threshold": self.detection_threshold,
                "snapshot": partial(bytes, output.getvalue()), "sharpness": 100.0, "plate_width": 120,
                "plate_height": 32, "crop_clipped": False}

class SimulatedCamera:
    """Stands in for the camera: a vehicle crosses the middle of the view every 4 s."""
    crossing = {"line": [[.5, 0], [.5, 1]], "direction": "positive_to_negative"}

    def __init__(self):
        self.step = 0

    def take(self):
        time.sleep(.2)
        step = self.step % 20
        self.step += 1
        return Frame(datetime.now(timezone.utc), {"x": .3 + .1 * step} if step < 6 else None, 1)

    def close(self):
        pass

def snapshot_jpeg(frame, plate=None):
    """The passage's snapshot: the frame, with the plate enlarged in its top-left corner.

    Encoding a full frame takes longer than reading its plate, and only one reading per
    passage becomes its snapshot, so readings keep the frame and encode it on publishing."""
    import cv2
    if plate is not None:
        height, width = frame.shape[:2]
        thumb_height = min(height, 120)
        thumb_width = min(width, max(1, round(plate.shape[1] * thumb_height / plate.shape[0])))
        frame = frame.copy()
        frame[:thumb_height, :thumb_width] = cv2.resize(plate, (thumb_width, thumb_height))
    ok, encoded = cv2.imencode(".jpg", frame)
    if not ok:
        raise RuntimeError("Snapshot encoding failed")
    return encoded.tobytes()


class InferenceSetupError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class YoloPaddleAdapter:
    """YOLOv11 vehicle/plate models plus PaddleOCR 3.x. No implicit weight downloads."""
    def __init__(self, settings: WorkerSettings):
        vehicle_weights, plate_weights = settings.vehicle_weights, settings.plate_weights
        ocr_det_dir, ocr_rec_dir = settings.paddle_det_model_dir, settings.paddle_rec_model_dir
        version = settings.model_version
        for path in (vehicle_weights, plate_weights):
            if not path or not Path(path).is_file():
                raise InferenceSetupError("MODELS_MISSING")
        if not version or version.startswith("simulated"):
            raise InferenceSetupError("MODEL_VERSION_INVALID")
        try:
            import torch
            import paddle
            from ultralytics import YOLO
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise InferenceSetupError("DEPENDENCIES_MISSING") from exc
        if not torch.cuda.is_available() or not paddle.is_compiled_with_cuda():
            raise InferenceSetupError("GPU_UNAVAILABLE")
        try:
            torch.ones(1, device="cuda:0").cpu()
            paddle.set_device("gpu:0")
            paddle.ones([1]).numpy()
        except Exception as exc:
            raise InferenceSetupError("GPU_UNAVAILABLE") from exc
        self.vehicle = YOLO(vehicle_weights)
        self.plate = YOLO(plate_weights)
        names = self.vehicle.names
        class_names = {str(name).strip().lower(): int(index) for index, name in
                       (names.items() if isinstance(names, dict) else enumerate(names))}
        required_classes = ("mobil", "motor", "truk", "bis")
        missing = [name for name in required_classes if name not in class_names]
        if missing:
            raise InferenceSetupError("MODEL_CLASSES_INVALID")
        self.vehicle_class_ids = [class_names[name] for name in required_classes]
        expected = {re.sub(r"[^a-z0-9]", "", name.lower()) for name in settings.plate_class_names.split(",")}
        self.plate_class_ids = [int(index) for index, name in self.plate.names.items()
                                if re.sub(r"[^a-z0-9]", "", str(name).lower()) in expected]
        if not self.plate_class_ids or self.plate.task != "detect":
            raise InferenceSetupError("MODEL_CLASSES_INVALID")
        if not all(path and Path(path).is_dir() for path in (ocr_det_dir, ocr_rec_dir)):
            raise InferenceSetupError("OCR_MODELS_MISSING")
        try:
            self.ocr = PaddleOCR(device="gpu:0", text_detection_model_dir=str(ocr_det_dir),
                                text_recognition_model_dir=str(ocr_rec_dir),
                                text_detection_model_name=settings.paddle_det_model_name,
                                text_recognition_model_name=settings.paddle_rec_model_name,
                                use_doc_orientation_classify=False,
                                use_doc_unwarping=False, use_textline_orientation=False)
        except Exception as exc:
            raise InferenceSetupError("OCR_INITIALIZATION_FAILED") from exc
        self.version = version
        self.vehicle_threshold = settings.vehicle_detection_confidence_threshold
        self.plate_threshold = settings.plate_detection_confidence_threshold
        self.ocr_threshold = settings.ocr_recognition_threshold

    def warm_up(self):
        """Run each model once. Their first call takes over ten seconds on this laptop's GPU, which
        would otherwise stall the first frames and miss the passages in them."""
        import cv2
        import numpy as np
        frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.putText(frame, "B 1234 CD", (40, 120), cv2.FONT_HERSHEY_SIMPLEX, 2, (255, 255, 255), 4)
        self.detect_vehicles(frame)
        self.plate.predict(frame[:400, :600], device=0, imgsz=832, verbose=False)
        list(self.ocr.predict(frame[50:150, :420]))

    def detect_vehicles(self, frame):
        # One vehicle often gets overlapping boxes with different labels (truk, bis, mobil); suppressing
        # overlaps across classes keeps one box per vehicle, so one vehicle is not two passages.
        result = self.vehicle.predict(frame, device=0, classes=self.vehicle_class_ids, agnostic_nms=True,
                                      conf=min(CONTINUE_TRACK_CONFIDENCE, self.vehicle_threshold),
                                      imgsz=640, iou=.45, verbose=False)[0]
        boxes = result.boxes.xyxy.cpu().tolist()
        class_ids = result.boxes.cls.cpu().tolist()
        scores = result.boxes.conf.cpu().tolist()
        return [VehicleDetection(tuple(box), str(self.vehicle.names[int(class_id)]), float(score))
                for box, class_id, score in zip(boxes, class_ids, scores)]

    def read_plates(self, frame, vehicle_boxes):
        """Read the plate in each vehicle box. The plate detector takes all the boxes in one call,
        which costs less than one call per vehicle."""
        height, width = frame.shape[:2]
        origins = [(max(0, int(x1)), max(0, int(y1))) for x1, y1, _, _ in vehicle_boxes]
        vehicles = [frame[top:min(height, int(y2)), left:min(width, int(x2))]
                    for (left, top), (_, _, x2, y2) in zip(origins, vehicle_boxes)]
        crops = [vehicle for vehicle in vehicles if vehicle.size]
        results = iter(self.plate.predict(crops, device=0, classes=self.plate_class_ids, conf=self.plate_threshold,
                                          imgsz=832, iou=.45, verbose=False) if crops else [])
        return [self.read_plate(frame, vehicle, next(results).boxes if vehicle.size else None, origin)
                for vehicle, origin in zip(vehicles, origins)]

    def read_plate(self, frame, vehicle, boxes, origin=(0, 0)):
        import cv2
        candidates = []
        if boxes is not None:
            for box, score in zip(boxes.xyxy.cpu().tolist(), boxes.conf.cpu().tolist()):
                a,b,c,d = map(int,box)
                clipped = a < 0 or b < 0 or c > vehicle.shape[1] or d > vehicle.shape[0]
                a,b,c,d = max(0,a),max(0,b),min(vehicle.shape[1],c),min(vehicle.shape[0],d)
                if c>a and d>b:
                    candidates.append((score, vehicle[b:d,a:c], clipped, (a, b, c, d)))
        if not candidates:
            return {"failure_type": "NO_PLATE_FOUND", "snapshot": partial(snapshot_jpeg, frame)}
        # Single lane: take the most confident plate candidate for this vehicle.
        confidence, crop, clipped, (a, b, c, d) = max(candidates, key=lambda item: item[0])
        # In frame coordinates, for the annotated view.
        plate_box = (origin[0] + a, origin[1] + b, origin[0] + c, origin[1] + d)
        sharpness = float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        snapshot = partial(snapshot_jpeg, frame, crop)
        texts, scores = [], []
        for result in self.ocr.predict(crop, text_rec_score_thresh=self.ocr_threshold):
            # PaddleOCR 3.x exposes a Result object whose ``json`` payload wraps
            # recognition fields in ``res``. Dictionaries keep this testable.
            data = result if isinstance(result, dict) else result.json
            if callable(data):
                data = data()
            payload = data.get("res", data)
            texts.extend(payload.get("rec_texts", []))
            scores.extend(float(s) for s in payload.get("rec_scores", []))
        selected = select_plate_text(texts, scores)
        if selected is None:
            return {"failure_type": "PLATE_UNREADABLE", "snapshot": snapshot, "plate_box": plate_box}
        return {"plate": selected.plate, "raw_ocr_text": selected.raw_text, "confidence_ocr": selected.confidence,
                "confidence_detection": confidence, "detection_threshold": self.plate_threshold,
                "snapshot": snapshot, "sharpness": sharpness,
                "plate_width": crop.shape[1], "plate_height": crop.shape[0], "crop_clipped": clipped,
                "plate_box": plate_box}
