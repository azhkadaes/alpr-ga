import {
  OCR_CONFIDENCE_THRESHOLD,
  type EvaluationResult,
  type InferenceEvent,
  type WhitelistEntry,
} from "./types";

/** Normalise a plate for comparison: uppercase, single-spaced. */
export function normalizePlate(plate: string): string {
  return plate.trim().toUpperCase().replace(/\s+/g, " ");
}

/** Indonesian plate format: 1-2 letters, 1-4 digits, 1-3 letters. */
export const PLATE_PATTERN = /^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$/;

export function isValidPlate(plate: string): boolean {
  return PLATE_PATTERN.test(normalizePlate(plate));
}

/**
 * The single source of truth for gate access decisions.
 * Pure function — used by the UI today and by the public API route later.
 */
export function evaluateInference(
  event: InferenceEvent,
  whitelist: WhitelistEntry[],
): EvaluationResult {
  const plate = normalizePlate(event.plate);
  const match = whitelist.find((w) => normalizePlate(w.nomorPelat) === plate);

  let result: Pick<EvaluationResult, "decision" | "reason" | "whitelistVerified" | "ownerName">;

  if (event.confidenceOcr < OCR_CONFIDENCE_THRESHOLD) {
    result = {
      decision: "Ditolak",
      reason: "LOW_CONFIDENCE",
      whitelistVerified: Boolean(match),
      ownerName: match?.namaPemilik ?? null,
    };
  } else if (!match) {
    result = {
      decision: "Ditolak",
      reason: "PLATE_NOT_REGISTERED",
      whitelistVerified: false,
      ownerName: null,
    };
  } else if (!match.status) {
    result = {
      decision: "Ditolak",
      reason: "ENTRY_DISABLED",
      whitelistVerified: true,
      ownerName: match.namaPemilik,
    };
  } else {
    result = {
      decision: "Diterima",
      reason: "WHITELIST_MATCH",
      whitelistVerified: true,
      ownerName: match.namaPemilik,
    };
  }

  return {
    ...result,
    log: {
      inferenceId: event.id,
      plate,
      confidenceOcr: event.confidenceOcr,
      confidenceDetection: event.confidenceDetection,
      whitelistVerified: result.whitelistVerified,
      ownerName: result.ownerName,
      decision: result.decision,
      reason: result.reason,
      responseMs: event.responseMs,
      timestamp: event.timestamp,
      cameraId: event.cameraId,
      snapshotUrl: event.snapshotUrl,
    },
  };
}
