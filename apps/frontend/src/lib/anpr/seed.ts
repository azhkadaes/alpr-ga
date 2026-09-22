import { evaluateInference } from "./evaluate";
import type { AccessLog, InferenceEvent, WhitelistEntry } from "./types";

export const SNAPSHOTS = [
  "https://images.unsplash.com/photo-1588362951121-3ee319b018b2?w=1200&h=700&fit=crop&auto=format",
  "https://images.unsplash.com/photo-1503376780353-7e6692767b70?w=1200&h=700&fit=crop&auto=format",
  "https://images.unsplash.com/photo-1552519507-da3b142c6e3d?w=1200&h=700&fit=crop&auto=format",
];

export const SEED_WHITELIST: WhitelistEntry[] = [
  { id: 1, nomorPelat: "KT 1234 US", namaPemilik: "Budi Santoso", status: true, catatan: "Kendaraan dinas" },
  { id: 2, nomorPelat: "KT 7788 AB", namaPemilik: "Dewi Rahayu", status: true },
  { id: 3, nomorPelat: "KB 3321 CD", namaPemilik: "Ahmad Fauzi", status: true },
  { id: 4, nomorPelat: "KT 1122 PQ", namaPemilik: "Siti Aminah", status: true },
  { id: 5, nomorPelat: "KT 3344 MN", namaPemilik: "Eko Prasetyo", status: true },
  { id: 6, nomorPelat: "KB 7712 EF", namaPemilik: "Rina Kusuma", status: false, catatan: "Akses ditangguhkan" },
  { id: 7, nomorPelat: "KT 5500 UV", namaPemilik: "Hendra Wijaya", status: true },
];

/** Plates used by the scan simulator — a mix of registered and unknown. */
export const SIMULATOR_PLATES = [
  "KT 1234 US",
  "KT 7788 AB",
  "KB 3321 CD",
  "KT 1122 PQ",
  "KT 5566 ZZ",
  "KT 9900 XY",
  "DA 4455 RS",
  "KB 7712 EF",
  "KT 3344 MN",
  "KT 0011 GH",
];

const SEED_RAW: Array<Pick<InferenceEvent, "plate" | "confidenceOcr" | "confidenceDetection" | "responseMs"> & { minutesAgo: number }> = [
  { plate: "KT 1234 US", confidenceOcr: 0.95, confidenceDetection: 0.97, responseMs: 312, minutesAgo: 4 },
  { plate: "KT 5566 ZZ", confidenceOcr: 0.62, confidenceDetection: 0.81, responseMs: 289, minutesAgo: 18 },
  { plate: "KT 7788 AB", confidenceOcr: 0.98, confidenceDetection: 0.99, responseMs: 204, minutesAgo: 33 },
  { plate: "KB 3321 CD", confidenceOcr: 0.91, confidenceDetection: 0.94, responseMs: 318, minutesAgo: 51 },
  { plate: "KT 9900 XY", confidenceOcr: 0.55, confidenceDetection: 0.72, responseMs: 401, minutesAgo: 66 },
  { plate: "KT 1122 PQ", confidenceOcr: 0.89, confidenceDetection: 0.93, responseMs: 275, minutesAgo: 84 },
  { plate: "DA 4455 RS", confidenceOcr: 0.77, confidenceDetection: 0.88, responseMs: 388, minutesAgo: 97 },
  { plate: "KT 3344 MN", confidenceOcr: 0.93, confidenceDetection: 0.96, responseMs: 241, minutesAgo: 112 },
  { plate: "KB 7712 EF", confidenceOcr: 0.88, confidenceDetection: 0.92, responseMs: 298, minutesAgo: 130 },
  { plate: "KT 0011 GH", confidenceOcr: 0.6, confidenceDetection: 0.79, responseMs: 512, minutesAgo: 151 },
  { plate: "KT 5500 UV", confidenceOcr: 0.96, confidenceDetection: 0.97, responseMs: 219, minutesAgo: 178 },
  { plate: "KT 7788 AB", confidenceOcr: 0.94, confidenceDetection: 0.95, responseMs: 263, minutesAgo: 205 },
];

/** Build seeded events + logs relative to `now` (called client-side only). */
export function buildSeed(now: Date): { events: InferenceEvent[]; logs: AccessLog[] } {
  const events: InferenceEvent[] = SEED_RAW.map((raw, i) => ({
    id: 300 + (SEED_RAW.length - i),
    plate: raw.plate,
    confidenceOcr: raw.confidenceOcr,
    confidenceDetection: raw.confidenceDetection,
    timestamp: new Date(now.getTime() - raw.minutesAgo * 60_000).toISOString(),
    cameraId: "CAM-01",
    snapshotUrl: SNAPSHOTS[i % SNAPSHOTS.length]!,
    responseMs: raw.responseMs,
  }));

  const logs: AccessLog[] = events.map((event, i) => ({
    id: events.length - i,
    ...evaluateInference(event, SEED_WHITELIST).log,
  }));

  return { events, logs };
}
