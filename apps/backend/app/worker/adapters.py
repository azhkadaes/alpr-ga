import io
import os
os.environ.setdefault("FLAGS_allocator_strategy", "auto_growth")
import re
from pathlib import Path
from typing import TypedDict
from PIL import Image, ImageDraw
from app.worker.vehicle_flow import VehicleDetection
from app.worker.ocr_text import select_plate_text
from app.worker.settings import WorkerSettings

class InferenceOutput(TypedDict):
    plate: str
    raw_ocr_text: str
    confidence_ocr: float
    confidence_detection: float
    detection_threshold: float
    image: bytes
    sharpness: float
    plate_width: int
    plate_height: int
    crop_clipped: bool

class SimulatedAdapter:
    version = "simulated-v1"
    def __init__(self, plate, confidence, detection_threshold):
        self.plate, self.confidence, self.detection_threshold = plate, confidence, detection_threshold
    def detect_vehicles(self, frame):
        if not frame:
            return []
        x = 640 * frame["x"]
        return [VehicleDetection((x - 112, 80, x + 112, 300), "truk", .98)]
    def infer(self, frame, vehicle_box):
        image = Image.new("RGB", (640, 360), "#18212d")
        ImageDraw.Draw(image).text((30, 160), "SIMULATED ALPR: " + self.plate, fill="white")
        output = io.BytesIO()
        image.save(output, "JPEG")
        return {"plate": self.plate, "raw_ocr_text": self.plate, "confidence_ocr": self.confidence,
                "confidence_detection": .98, "detection_threshold": self.detection_threshold,
                "image": output.getvalue(), "sharpness": 100.0, "plate_width": 120,
                "plate_height": 32, "crop_clipped": False}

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

    def detect_vehicles(self, frame):
        result = self.vehicle.predict(frame, device=0, classes=self.vehicle_class_ids,
                                      conf=self.vehicle_threshold, imgsz=640, iou=.45, verbose=False)[0]
        boxes = result.boxes.xyxy.cpu().tolist()
        class_ids = result.boxes.cls.cpu().tolist()
        scores = result.boxes.conf.cpu().tolist()
        return [VehicleDetection(tuple(box), str(self.vehicle.names[int(class_id)]), float(score))
                for box, class_id, score in zip(boxes, class_ids, scores)]

    def infer(self, frame, vehicle_box):
        import cv2
        candidates = []
        height, width = frame.shape[:2]
        x1, y1, x2, y2 = vehicle_box
        x1, y1, x2, y2 = max(0,int(x1)), max(0,int(y1)), min(width,int(x2)), min(height,int(y2))
        vehicle = frame[y1:y2, x1:x2]
        if vehicle.size:
            boxes = self.plate.predict(vehicle, device=0, classes=self.plate_class_ids,
                                      conf=self.plate_threshold, imgsz=832, iou=.45, verbose=False)[0].boxes
            for box, score in zip(boxes.xyxy.cpu().tolist(), boxes.conf.cpu().tolist()):
                a,b,c,d = map(int,box)
                clipped = a < 0 or b < 0 or c > vehicle.shape[1] or d > vehicle.shape[0]
                a,b,c,d = max(0,a),max(0,b),min(x2-x1,c),min(y2-y1,d)
                if c>a and d>b:
                    candidates.append((score, vehicle[b:d,a:c], clipped))
        if not candidates:
            ok, encoded = cv2.imencode(".jpg", frame)
            return {"failure_type": "DETECTION_FAILED", "ocr_status": "not_started",
                    "image": encoded.tobytes() if ok else None}
        # Single lane: take the most confident plate candidate for this event.
        confidence, crop, clipped = max(candidates, key=lambda item: item[0])
        sharpness = float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        thumb_height = min(height, 120)
        thumb_width = min(width, max(1, round(crop.shape[1] * thumb_height / crop.shape[0])))
        evidence = frame.copy()
        evidence[:thumb_height, :thumb_width] = cv2.resize(crop, (thumb_width, thumb_height))
        ok, encoded = cv2.imencode(".jpg", evidence)
        if not ok:
            raise RuntimeError("Snapshot encoding failed")
        image = encoded.tobytes()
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
            return {"failure_type": "OCR_FAILED", "ocr_status": "unreadable_or_ambiguous", "image": image}
        return {"plate": selected.plate, "raw_ocr_text": selected.raw_text, "confidence_ocr": selected.confidence,
                "confidence_detection": confidence, "detection_threshold": self.plate_threshold,
                "image": image, "sharpness": sharpness,
                "plate_width": crop.shape[1], "plate_height": crop.shape[0], "crop_clipped": clipped}
