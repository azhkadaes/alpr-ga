from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, protected_namespaces=())

class InferenceEventIn(Strict):
    detection_id: int = Field(ge=1)
    plate: str = Field(min_length=2, max_length=15)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)
    timestamp: datetime
    response_ms: int = Field(ge=0)

class Login(Strict):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)

class NewUser(Login):
    password: str = Field(min_length=12, max_length=256)
    role: Literal["admin", "security_officer"] = "security_officer"

class UserPatch(Strict):
    role: Literal["admin", "security_officer"] | None = None
    active: bool | None = None
    password: str | None = Field(None, min_length=12, max_length=256)

class DeviceInput(Strict):
    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    kind: Literal["inference_worker", "gate_controller"]
    camera_id: str = Field("CAM-01", max_length=80)
    gate_id: str = Field("GATE-01", max_length=80)

class DevicePatch(Strict):
    active: bool | None = None
    rotate_key: bool = False

class EventInput(InferenceEventIn):
    model_version: str | None = Field(None, max_length=100)
    raw_ocr_text: str | None = Field(None, max_length=64)
    detection_threshold: float | None = Field(None, ge=0, le=1)
    @field_validator("timestamp")
    @classmethod
    def aware(cls, value):
        if value.tzinfo is None:
            raise ValueError("timestamp must include timezone")
        return value.astimezone(timezone.utc)

class FrameReading(Strict):
    frame_id: str = Field(min_length=1, max_length=80)
    timestamp: datetime
    plate: str = Field(min_length=2, max_length=15)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)

    @field_validator("timestamp")
    @classmethod
    def aware(cls, value):
        return EventInput.aware(value)


class RecognitionContext(Strict):
    track_id: str = Field(min_length=1, max_length=80)
    vehicle_class: Literal["mobil", "motor", "truk", "bis"]
    source: Literal["real", "simulated"]
    triggered_at: datetime
    selected_frame_id: str | None = Field(None, max_length=80)
    readings: list[FrameReading] = Field(default_factory=list, max_length=6)

    @field_validator("triggered_at")
    @classmethod
    def aware(cls, value):
        return EventInput.aware(value)

    @model_validator(mode="after")
    def distinct_frames(self):
        if len({r.frame_id for r in self.readings}) != len(self.readings):
            raise ValueError("Frame identifiers must be distinct")
        if len({r.timestamp for r in self.readings}) != len(self.readings):
            raise ValueError("Capture times must be distinct")
        if any(r.timestamp > self.triggered_at for r in self.readings):
            raise ValueError("Readings cannot occur after the crossing")
        if self.selected_frame_id and self.selected_frame_id not in {r.frame_id for r in self.readings}:
            raise ValueError("Selected frame must be included in readings")
        return self


class RuntimeState(Strict):
    state: Literal["starting", "ready", "blocked", "degraded", "stopped"]
    code: Literal["STARTING", "READY", "SIMULATED", "MODELS_MISSING", "MODEL_CLASSES_INVALID",
                  "MODEL_VERSION_INVALID", "GPU_UNAVAILABLE", "DEPENDENCIES_MISSING",
                  "OCR_MODELS_MISSING", "OCR_INITIALIZATION_FAILED", "CAMERA_CONFIG_MISSING",
                  "CAMERA_DISCONNECTED", "INFERENCE_FAILED", "STOPPED"]
    camera_state: Literal["waiting", "streaming", "disconnected", "simulated"] = "waiting"
    last_frame_at: datetime | None = None
    torch_gpu: bool = False
    paddle_gpu: bool = False

    @field_validator("last_frame_at")
    @classmethod
    def aware(cls, value):
        return EventInput.aware(value) if value else None


class Heartbeat(Strict):
    runtime: RuntimeState | None = None


class CrossingConfig(Strict):
    line: tuple[tuple[float, float], tuple[float, float]]
    direction: Literal["positive_to_negative", "negative_to_positive"]

    @model_validator(mode="after")
    def geometry(self):
        import math
        if any(not math.isfinite(v) or not 0 <= v <= 1 for p in self.line for v in p):
            raise ValueError("Line coordinates must be normalized to 0..1")
        if self.line[0] == self.line[1]:
            raise ValueError("Line endpoints must differ")
        return self


class Start(Strict):
    client_event_id: str = Field(min_length=1, max_length=80)
    camera_id: str = Field(min_length=1, max_length=80)
    recognition_context: RecognitionContext | None = None

class FailureInput(Strict):
    detection_id: int = Field(ge=1)
    failure_type: Literal["DETECTION_FAILED", "OCR_FAILED", "OCR_LOW_CONFIDENCE", "INVALID_RESULT", "WORKER_TIMEOUT", "PUBLISH_FAILED"]
    detection_status: str = Field(max_length=40)
    ocr_status: str = Field(max_length=40)
    timestamp: datetime
    response_ms: int = Field(0, ge=0)
    @field_validator("timestamp")
    @classmethod
    def aware(cls, value):
        return EventInput.aware(value)

class WhitelistCreate(Strict):
    id: int | None = Field(None, ge=1)
    nomor_pelat: str = Field(min_length=2, max_length=15)
    nama_pemilik: str = Field(min_length=1, max_length=80)
    status: bool = True
    catatan: str | None = Field(None, max_length=140)

class WhitelistPatch(Strict):
    nomor_pelat: str | None = Field(None, min_length=2, max_length=15)
    nama_pemilik: str | None = Field(None, min_length=1, max_length=80)
    status: bool | None = None
    catatan: str | None = Field(None, max_length=140)

class Ack(Strict):
    status: Literal["acknowledged", "executed", "failed"]
    message: str = Field("", max_length=255)

class Simulation(Strict):
    plate: str = "KT 1234 US"
    confidence_ocr: float = Field(0.95, ge=0, le=1)
