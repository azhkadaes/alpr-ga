from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

Decision = Literal["Diterima", "Ditolak"]
DecisionReason = Literal[
    "WHITELIST_MATCH",
    "PLATE_NOT_REGISTERED",
    "ENTRY_DISABLED",
    "LOW_CONFIDENCE",
]


class InferenceEventIn(BaseModel):
    plate: str = Field(min_length=2, max_length=15)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)
    timestamp: datetime
    camera_id: str
    snapshot_url: str
    response_ms: int = Field(ge=0)


class InferenceEvent(InferenceEventIn):
    id: int


class WhitelistEntryIn(BaseModel):
    nomor_pelat: str
    nama_pemilik: str
    status: bool = True
    catatan: Optional[str] = None


class WhitelistEntry(WhitelistEntryIn):
    id: int
    created_at: datetime
    updated_at: datetime


class AccessLog(BaseModel):
    id: int
    inference_id: int
    plate: str
    confidence_ocr: float
    confidence_detection: float
    whitelist_verified: bool
    owner_name: Optional[str]
    decision: Decision
    reason: DecisionReason
    response_ms: int
    timestamp: datetime
    camera_id: str
    snapshot_url: str


class InferenceResponse(BaseModel):
    event: InferenceEvent
    log: AccessLog
    gate_open: bool
