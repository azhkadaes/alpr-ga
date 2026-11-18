/** Browser-facing shapes of the API's responses; api.ts maps the wire format to these. */

export interface WhitelistEntry {
  id: number;
  nomorPelat: string;
  namaPemilik: string;
  /** true = aktif (boleh masuk) */
  status: boolean;
  catatan?: string | undefined;
}

export type Decision = "Diterima" | "Ditolak";

export type DecisionReason =
  "WHITELIST_MATCH" | "PLATE_NOT_REGISTERED" | "ENTRY_DISABLED" | "LOW_CONFIDENCE";

export type PassageStatus = "processing" | "decided" | "failed" | "expired";

export type RecognitionFailureType = "NO_PLATE_FOUND" | "PLATE_UNREADABLE" | "TIMED_OUT";

/** Why the worker's plate readings did not confirm a plate (failure type PLATE_UNREADABLE). */
export type UnconfirmedReason =
  "no_acceptable_candidate" | "ambiguous_plate" | "insufficient_confirmation";

/** One vehicle crossing the approach line, as the monitor shows it. */
export interface Passage {
  id: number;
  cameraId: string;
  status: PassageStatus;
  /** Time of the frame in which the vehicle crossed the approach line. */
  crossedAt: string;
  snapshotUrl: string | null;
  confirmedPlate: string | null;
  confidenceOcr: number | null;
  confidenceDetection: number | null;
  accessDecision: Decision | null;
  reason: DecisionReason | null;
  ownerName: string | null;
  failureType: RecognitionFailureType | null;
  unconfirmedReason: UnconfirmedReason | null;
  source: "real" | "simulated" | null;
  /** How many plate readings agree with the most common one; null when none were sent. */
  confirmationCount: number | null;
  gateCommandStatus: string | null;
  /** Crossing to the first display of the access decision (ADR 0001); null until displayed. */
  passageLatencyMs: number | null;
}

/** A passage with an access decision; the API guarantees it has a confirmed plate. */
export interface DecidedPassage extends Passage {
  status: "decided";
  confirmedPlate: string;
  confidenceOcr: number;
  confidenceDetection: number;
  accessDecision: Decision;
  reason: DecisionReason;
}

export interface AccessLog {
  id: number;
  inferenceId: number;
  plate: string;
  confidenceOcr: number;
  confidenceDetection: number;
  whitelistVerified: boolean;
  ownerName: string | null;
  decision: Decision;
  reason: DecisionReason;
  responseMs: number;
  timestamp: string;
  cameraId: string;
  snapshotUrl: string;
}

export const REASON_LABEL: Record<DecisionReason, string> = {
  WHITELIST_MATCH: "Pelat terdaftar dan aktif",
  PLATE_NOT_REGISTERED: "Pelat tidak terdaftar di whitelist",
  ENTRY_DISABLED: "Pelat terdaftar tetapi status nonaktif",
  LOW_CONFIDENCE: "Confidence OCR di bawah ambang batas",
};
