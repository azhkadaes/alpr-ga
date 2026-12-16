from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, protected_namespaces=())

def aware(value):
    if value.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return value.astimezone(timezone.utc)

# Where the worker reads the camera from: the recorded gate clip, the NVR's live stream or a webcam
# attached to the worker's computer.
CameraSource = Literal["clip", "nvr", "webcam"]

class Login(Strict):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)

class PassageStart(Strict):
    client_passage_id: str = Field(min_length=1, max_length=80,
        description="The worker's own id for the passage; republishing with it is idempotent")
    camera_id: str = Field(min_length=1, max_length=80)
    crossed_at: datetime = Field(description="Time of the frame in which the vehicle crossed the approach line")
    _aware = field_validator("crossed_at")(aware)

class PlateReading(Strict):
    frame_id: str = Field(min_length=1, max_length=80)
    timestamp: datetime
    plate: str = Field(min_length=2, max_length=15)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)
    _aware = field_validator("timestamp")(aware)


class RecognitionContext(Strict):
    track_id: str = Field(min_length=1, max_length=80)
    vehicle_class: Literal["mobil", "motor", "truk", "bis"]
    source: Literal["real", "simulated"]
    # None for the simulated worker, which has no camera.
    camera_source: CameraSource | None = None
    selected_frame_id: str | None = Field(None, max_length=80)
    readings: list[PlateReading] = Field(default_factory=list, max_length=6)
    # Why the readings did not confirm a plate; the dashboard explains it to the officer.
    unconfirmed_reason: Literal["no_acceptable_candidate", "ambiguous_plate",
                                "insufficient_confirmation"] | None = None


class ConfirmedPlate(Strict):
    plate: str = Field(min_length=2, max_length=15)
    raw_ocr_text: str | None = Field(None, max_length=64)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)
    model_version: str = Field(min_length=1, max_length=100)
    recognition_context: RecognitionContext


class RecognitionFailure(Strict):
    failure_type: Literal["NO_PLATE_FOUND", "PLATE_UNREADABLE"] = Field(
        description="NO_PLATE_FOUND: no plate found on the vehicle; PLATE_UNREADABLE: plate unreadable or "
                    "unconfirmed (the recognition context's unconfirmed_reason says which)")
    recognition_context: RecognitionContext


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
    # The camera source the worker is reading now, and those it has configured to switch to.
    camera_source: CameraSource | None = None
    camera_sources: list[CameraSource] = Field(default_factory=list, max_length=3)

    @field_validator("last_frame_at")
    @classmethod
    def aware(cls, value):
        return aware(value) if value else None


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


class WhitelistCreate(Strict):
    id: int | None = Field(None, ge=1)
    nomor_pelat: str = Field(max_length=15)
    nama_pemilik: str = Field(min_length=1, max_length=80)
    status: bool = True
    catatan: str | None = Field(None, max_length=140)

class WhitelistPatch(Strict):
    nomor_pelat: str | None = Field(None, max_length=15)
    nama_pemilik: str | None = Field(None, min_length=1, max_length=80)
    status: bool | None = None
    catatan: str | None = Field(None, max_length=140)

class Ack(Strict):
    # waiting: the gate is still open for an earlier passage; the command stays pending.
    status: Literal["waiting", "acknowledged", "executed", "failed"]
    message: str = Field("", max_length=255)
