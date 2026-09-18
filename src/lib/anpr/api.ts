/**
 * HTTP client for the Gerbang OIKN backend (see docs/API_CONTRACT.md).
 *
 * This is the single place where the backend's snake_case payloads are mapped
 * to the camelCase shapes the UI already uses. Nothing else in the app should
 * call `fetch`. Today the UI still reads from the local store; switching to the
 * backend means calling these functions from `store.tsx` — no component changes.
 */

import type { AccessLog, Decision, InferenceEvent, InferenceEventInput, WhitelistEntry } from "./types";

export const API_BASE_URL: string =
  (import.meta.env["VITE_API_BASE_URL"] as string | undefined) ?? "/api/v1";

/** Backend is reachable only when a base URL was configured explicitly. */
export const API_ENABLED = Boolean(import.meta.env["VITE_API_BASE_URL"]);

export type ApiErrorCode =
  | "VALIDATION_ERROR"
  | "UNAUTHORIZED"
  | "NOT_FOUND"
  | "PLATE_DUPLICATE"
  | "INVALID_PLATE_FORMAT"
  | "RATE_LIMITED"
  | "INTERNAL_ERROR"
  | "NETWORK_ERROR";

export class ApiError extends Error {
  readonly code: ApiErrorCode;
  readonly field: string | undefined;
  readonly status: number;

  constructor(code: ApiErrorCode, message: string, status: number, field?: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.field = field;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("NETWORK_ERROR", "Tidak dapat terhubung ke server", 0);
  }

  if (response.status === 204) return undefined as T;

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const err = (payload as { error?: { code?: ApiErrorCode; message?: string; field?: string } } | null)
      ?.error;
    throw new ApiError(
      err?.code ?? "INTERNAL_ERROR",
      err?.message ?? "Terjadi kesalahan pada server",
      response.status,
      err?.field,
    );
  }

  return payload as T;
}

/* ------------------------------------------------------------------ */
/* Wire shapes (snake_case, exactly as the contract specifies)         */
/* ------------------------------------------------------------------ */

interface WireEvent {
  id: number;
  plate: string;
  confidence_ocr: number;
  confidence_detection: number;
  timestamp: string;
  camera_id: string;
  snapshot_url: string;
  response_ms: number;
}

interface WireLog extends Omit<WireEvent, "id"> {
  id: number;
  inference_id: number;
  whitelist_verified: boolean;
  owner_name: string | null;
  decision: Decision;
  reason: AccessLog["reason"];
}

interface WireWhitelist {
  id: number;
  nomor_pelat: string;
  nama_pemilik: string;
  status: boolean;
  catatan?: string | null;
}

interface WirePage<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface DailyStats {
  date: string;
  totalScans: number;
  accepted: number;
  rejected: number;
  avgResponseMs: number;
}

export interface WhitelistStats {
  total: number;
  aktif: number;
  nonaktif: number;
}

/* ------------------------------------------------------------------ */
/* Mappers                                                             */
/* ------------------------------------------------------------------ */

const toEvent = (w: WireEvent): InferenceEvent => ({
  id: w.id,
  plate: w.plate,
  confidenceOcr: w.confidence_ocr,
  confidenceDetection: w.confidence_detection,
  timestamp: w.timestamp,
  cameraId: w.camera_id,
  snapshotUrl: w.snapshot_url,
  responseMs: w.response_ms,
});

const toLog = (w: WireLog): AccessLog => ({
  id: w.id,
  inferenceId: w.inference_id,
  plate: w.plate,
  confidenceOcr: w.confidence_ocr,
  confidenceDetection: w.confidence_detection,
  whitelistVerified: w.whitelist_verified,
  ownerName: w.owner_name,
  decision: w.decision,
  reason: w.reason,
  responseMs: w.response_ms,
  timestamp: w.timestamp,
  cameraId: w.camera_id,
  snapshotUrl: w.snapshot_url,
});

const toWhitelist = (w: WireWhitelist): WhitelistEntry => ({
  id: w.id,
  nomorPelat: w.nomor_pelat,
  namaPemilik: w.nama_pemilik,
  status: w.status,
  catatan: w.catatan ?? undefined,
});

const fromWhitelist = (e: Omit<WhitelistEntry, "id">) => ({
  nomor_pelat: e.nomorPelat,
  nama_pemilik: e.namaPemilik,
  status: e.status,
  catatan: e.catatan ?? null,
});

const toPage = <W, T>(w: WirePage<W>, map: (item: W) => T): Page<T> => ({
  items: w.items.map(map),
  total: w.total,
  page: w.page,
  pageSize: w.page_size,
});

function qs(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}

/* ------------------------------------------------------------------ */
/* Endpoints                                                           */
/* ------------------------------------------------------------------ */

export interface InferenceResult {
  event: InferenceEvent;
  log: AccessLog;
  gateOpen: boolean;
}

export interface LogQuery {
  q?: string;
  decision?: Decision;
  dateFrom?: string;
  dateTo?: string;
  sort?: "timestamp" | "plate" | "confidence_ocr" | "response_ms";
  order?: "asc" | "desc";
  page?: number;
  pageSize?: number;
}

const logParams = (query: LogQuery) => ({
  q: query.q,
  decision: query.decision,
  date_from: query.dateFrom,
  date_to: query.dateTo,
  sort: query.sort,
  order: query.order,
  page: query.page,
  page_size: query.pageSize,
});

export const api = {
  /** POST /inferences — used by the ANPR device; also backs "Simulasi Scan". */
  async createInference(input: InferenceEventInput): Promise<InferenceResult> {
    const w = await request<{ event: WireEvent; log: WireLog; gate_open: boolean }>("/inferences", {
      method: "POST",
      body: JSON.stringify({
        plate: input.plate,
        confidence_ocr: input.confidenceOcr,
        confidence_detection: input.confidenceDetection,
        timestamp: input.timestamp,
        camera_id: input.cameraId,
        snapshot_url: input.snapshotUrl,
        response_ms: input.responseMs,
      }),
    });
    return { event: toEvent(w.event), log: toLog(w.log), gateOpen: w.gate_open };
  },

  /** GET /inferences/latest — live feed + latest result cards. */
  async latestInference(): Promise<InferenceResult | null> {
    const w = await request<{ event: WireEvent; log: WireLog; gate_open: boolean } | undefined>(
      "/inferences/latest",
    );
    return w ? { event: toEvent(w.event), log: toLog(w.log), gateOpen: w.gate_open } : null;
  },

  /** GET /logs — access log table, filters, pagination. */
  async listLogs(query: LogQuery = {}): Promise<Page<AccessLog>> {
    return toPage(await request<WirePage<WireLog>>(`/logs${qs(logParams(query))}`), toLog);
  },

  /** GET /logs/{id} — detail drawer. */
  async getLog(id: number): Promise<AccessLog> {
    return toLog(await request<WireLog>(`/logs/${id}`));
  },

  /** GET /logs/export.csv — CSV export button. */
  exportLogsUrl(query: LogQuery = {}): string {
    return `${API_BASE_URL}/logs/export.csv${qs(logParams(query))}`;
  },

  /** GET /stats/daily — monitor stat cards. */
  async dailyStats(date?: string): Promise<DailyStats> {
    const w = await request<{
      date: string;
      total_scans: number;
      accepted: number;
      rejected: number;
      avg_response_ms: number;
    }>(`/stats/daily${qs({ date })}`);
    return {
      date: w.date,
      totalScans: w.total_scans,
      accepted: w.accepted,
      rejected: w.rejected,
      avgResponseMs: w.avg_response_ms,
    };
  },

  /** GET /whitelist — whitelist table. */
  async listWhitelist(
    query: { q?: string; status?: boolean; page?: number; pageSize?: number } = {},
  ): Promise<Page<WhitelistEntry>> {
    const w = await request<WirePage<WireWhitelist>>(
      `/whitelist${qs({ q: query.q, status: query.status, page: query.page, page_size: query.pageSize })}`,
    );
    return toPage(w, toWhitelist);
  },

  /** GET /whitelist/stats — the three stat cards. */
  whitelistStats(): Promise<WhitelistStats> {
    return request<WhitelistStats>("/whitelist/stats");
  },

  /** POST /whitelist — "Tambah Kendaraan" dialog. */
  async createWhitelist(data: Omit<WhitelistEntry, "id">): Promise<WhitelistEntry> {
    return toWhitelist(
      await request<WireWhitelist>("/whitelist", {
        method: "POST",
        body: JSON.stringify(fromWhitelist(data)),
      }),
    );
  },

  /** PATCH /whitelist/{id} — edit dialog and the status toggle. */
  async updateWhitelist(id: number, data: Partial<Omit<WhitelistEntry, "id">>): Promise<WhitelistEntry> {
    const body: Record<string, unknown> = {};
    if (data.nomorPelat !== undefined) body["nomor_pelat"] = data.nomorPelat;
    if (data.namaPemilik !== undefined) body["nama_pemilik"] = data.namaPemilik;
    if (data.status !== undefined) body["status"] = data.status;
    if (data.catatan !== undefined) body["catatan"] = data.catatan ?? null;
    return toWhitelist(
      await request<WireWhitelist>(`/whitelist/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
    );
  },

  /** DELETE /whitelist/{id} — delete confirmation dialog. */
  deleteWhitelist(id: number): Promise<void> {
    return request<void>(`/whitelist/${id}`, { method: "DELETE" });
  },

  /** POST /demo/reset — "Reset data demo" button (demo mode only). */
  resetDemo(): Promise<void> {
    return request<void>("/demo/reset", { method: "POST" });
  },
};
