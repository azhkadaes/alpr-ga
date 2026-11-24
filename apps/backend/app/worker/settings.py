"""Settings for the native worker and the simulated gate controller, read once from apps/backend/.env."""
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_ROOT

REPOSITORY_ROOT = BACKEND_ROOT.parent.parent if BACKEND_ROOT.parent.name == "apps" else BACKEND_ROOT


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT / ".env", extra="ignore", protected_namespaces=())
    api_base_url: str = "http://127.0.0.1:8000/api/v1"
    worker_device_id: str = "worker-01"
    worker_api_key: str = ""
    worker_heartbeat_interval_seconds: int = Field(10, ge=1)
    controller_device_id: str = "controller-01"
    controller_api_key: str = ""
    # The Arduino that opens the real gate (`app.worker.controller --gate arduino`), e.g. COM3.
    gate_serial_port: str = ""
    gate_serial_baudrate: int = 9600
    # The recorded gate clip (a video file), the NVR's live stream (an RTSP URL) and a webcam attached to
    # this computer (its device index, 0 for a laptop's built-in camera); `app.cli camera-source` chooses
    # which one the worker reads.
    cctv_source: str = ""
    nvr_source: str = ""
    webcam_source: str = ""
    frame_sample_interval_seconds: float = Field(.1, ge=.05)
    model_version: str = ""
    vehicle_weights: Path | None = None
    plate_weights: Path | None = None
    # Comma-separated, matched against the plate detector's class names.
    plate_class_names: str = "plate,licenseplate,licenceplate,numberplate,plat,pelat"
    vehicle_detection_confidence_threshold: float = Field(.25, ge=0, le=1)
    plate_detection_confidence_threshold: float = Field(.25, ge=0, le=1)
    ocr_recognition_threshold: float = Field(0, ge=0, le=1)
    paddle_det_model_dir: Path | None = None
    paddle_rec_model_dir: Path | None = None
    paddle_det_model_name: str = "PP-OCRv5_mobile_det"
    paddle_rec_model_name: str = "en_PP-OCRv5_mobile_rec"

    @field_validator("vehicle_weights", "plate_weights", "paddle_det_model_dir", "paddle_rec_model_dir")
    @classmethod
    def from_repository_root(cls, value):
        # Model paths resolve the same way whichever directory the worker starts from.
        return value if value is None or value.is_absolute() else REPOSITORY_ROOT / value

    @field_validator("cctv_source")
    @classmethod
    def video_file_from_repository_root(cls, value):
        # A video file named relative to the repository plays whichever directory the worker starts from.
        in_repository = REPOSITORY_ROOT / value
        return str(in_repository) if value and not Path(value).is_absolute() and in_repository.is_file() else value
