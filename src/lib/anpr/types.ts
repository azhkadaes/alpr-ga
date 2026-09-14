/**
 * Shared contract between the ANPR edge device, the decision engine, and the UI.
 * Keep this file free of React / browser code — a future
 * `POST /api/public/inference` server route imports the same types.
 */

/** Payload an ANPR camera / edge script sends for one plate detection. */
export interface InferenceEvent {
  /** Monotonic inference id assigned by the device or the store. */
  id: number;
  /** Recognised plate text, e.g. "KT 1234 US". */
  plate: string;
  /** OCR confidence, 0..1 */
  confidenceOcr: number;
  /** Plate-detection confidence, 0..1 */
  confidenceDetection: number;
  /** ISO 8601 timestamp of capture. */
  timestamp: string;
  /** Camera identifier, e.g. "CAM-01". */
  cameraId: string;
  /** Publicly reachable snapshot URL for the frame. */
  snapshotUrl: string;
  /** Device-side processing time in milliseconds. */
  responseMs: number;
}

/** Payload accepted by the future public API (id is assigned server-side). */
export type InferenceEventInput = Omit<InferenceEvent, "id">;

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
  | "WHITELIST_MATCH"
  | "PLATE_NOT_REGISTERED"
  | "ENTRY_DISABLED"
  | "LOW_CONFIDENCE"
  | "GUARD_OVERRIDE";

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
  /** true bila satpam memberi akses manual sekali pakai. */
  overridden?: boolean;
  /** Waktu (ISO) saat satpam menekan "Izinkan Sekali". */
  overriddenAt?: string;
  /** Keputusan mesin sebelum override. */
  originalDecision?: Decision;
  /** Alasan mesin sebelum override. */
  originalReason?: DecisionReason;
}

export interface EvaluationResult {
  decision: Decision;
  reason: DecisionReason;
  whitelistVerified: boolean;
  ownerName: string | null;
  /** Log record ready to persist (id assigned by the store). */
  log: Omit<AccessLog, "id">;
}

/** Minimum OCR confidence before a match is trusted. */
export const OCR_CONFIDENCE_THRESHOLD = 0.7;

export const REASON_LABEL: Record<DecisionReason, string> = {
  WHITELIST_MATCH: "Pelat terdaftar dan aktif",
  PLATE_NOT_REGISTERED: "Pelat tidak terdaftar di whitelist",
  ENTRY_DISABLED: "Pelat terdaftar tetapi status nonaktif",
  LOW_CONFIDENCE: "Confidence OCR di bawah ambang batas",
  GUARD_OVERRIDE: "Akses sekali pakai diberikan satpam",
};
