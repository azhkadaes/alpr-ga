/**
 * HTTP client for the Gerbang OIKN backend (see docs/API_CONTRACT.md).
 *
 * This is the single place where the backend's snake_case payloads are mapped
 * to the camelCase shapes the UI already uses. Nothing else in the app should
 * call `fetch`. The store uses these functions to read persisted backend data.
 */

import type { AccessLog, Decision, InferenceEvent, WhitelistEntry } from "./types";

export const API_BASE_URL: string =
  (import.meta.env["VITE_API_BASE_URL"] as string | undefined) ?? "/api/v1";

export type ApiErrorCode =
  | "FORBIDDEN"
  | "CONFLICT"
  | "EVENT_CLOSED"
  | "SNAPSHOT_EXPIRED"
  | "IDEMPOTENCY_CONFLICT"
  | "VALIDATION_ERROR"
  | "UNAUTHORIZED"
  | "NOT_FOUND"
  | "PLATE_DUPLICATE"
  | "INVALID_PLATE_FORMAT"
  | "INSUFFICIENT_CONFIRMATION"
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
      credentials: "include",
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("NETWORK_ERROR", "Tidak dapat terhubung ke server", 0);
  }

  if (response.status === 204) return undefined as T;

  const payload: unknown = await response.json().catch(() => null);

  if (!response.ok) {
    const err = (
      payload as { error?: { code?: ApiErrorCode; message?: string; field?: string } } | null
    )?.error;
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
  me: (signal?: AbortSignal) => request<User>("/auth/me", { signal: signal ?? null }),
  login: (username: string, password: string) =>
    request<User>("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  async monitor(signal?: AbortSignal): Promise<MonitorState> {
    const w = await request<WireMonitor>("/monitor/current", { signal: signal ?? null });
    const passage = w.current_passage;
    return {
      checkedAt: w.checked_at,
      currentPassage: passage
        ? {
            id: passage.id,
            cameraId: passage.camera_id,
            status: passage.status,
            startedAt: passage.started_at,
            inferenceId: passage.inference_id,
            failureType: passage.failure_type,
            ocrStatus: passage.ocr_status,
            snapshotUrl: passage.snapshot_url,
            commandStatus: passage.command_status,
            confirmationCount: passage.confirmation_count,
            source: passage.recognition_context?.source ?? null,
          }
        : null,
      lastResult: w.last_result
        ? {
            event: toEvent(w.last_result.event),
            log: toLog(w.last_result.log),
            gateOpen: w.last_result.gate_open,
          }
        : null,
      devices: w.devices.map(toHealth),
    };
  },
  health: async (): Promise<DeviceHealth[]> =>
    (await request<WireHealth[]>("/devices/health")).map(toHealth),
  failures: async (signal?: AbortSignal): Promise<FailureEvent[]> =>
    (await request<WireFailure[]>("/inference-failures", { signal: signal ?? null })).map((w) => ({
      id: w.id,
      cameraId: w.camera_id,
      failureType: w.failure_type,
      timestamp: w.timestamp,
    })),
  commands: async (signal?: AbortSignal): Promise<GateCommand[]> =>
    (await request<WireCommand[]>("/gate-commands", { signal: signal ?? null })).map((w) => ({
      id: w.id,
      inferenceId: w.inference_id,
      status: w.status,
      issuedAt: w.issued_at,
    })),
  displayed: (id: number) => request<void>(`/inferences/${id}/displayed`, { method: "POST" }),
  async simulate(plate?: string): Promise<InferenceResult> {
    const w = await request<{ event: WireEvent; log: WireLog; gate_open: boolean }>(
      "/demo/inferences",
      { method: "POST", body: JSON.stringify(plate ? { plate } : {}) },
    );
    return { event: toEvent(w.event), log: toLog(w.log), gateOpen: w.gate_open };
  },
  users: () => request<User[]>("/users"),
  createUser: (username: string, password: string) =>
    request<User>("/users", { method: "POST", body: JSON.stringify({ username, password }) }),
  updateUser: (id: number, active: boolean) =>
    request<User>(`/users/${id}`, { method: "PATCH", body: JSON.stringify({ active }) }),
  devices: () => request<DeviceRecord[]>("/devices"),
  rotateDevice: (id: string) =>
    request<DeviceRecord>(`/devices/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ rotate_key: true }),
    }),
  createDevice: (id: string, kind: string) =>
    request<DeviceRecord>("/devices", { method: "POST", body: JSON.stringify({ id, kind }) }),
  updateDevice: (id: string, active: boolean) =>
    request<DeviceRecord>(`/devices/${id}`, { method: "PATCH", body: JSON.stringify({ active }) }),
  /** GET /inferences/latest — live feed + latest result cards. */
  async latestInference(): Promise<InferenceResult | null> {
    const w = await request<{ event: WireEvent; log: WireLog; gate_open: boolean } | undefined>(
      "/inferences/latest",
    );
    return w ? { event: toEvent(w.event), log: toLog(w.log), gateOpen: w.gate_open } : null;
  },

  /** GET /logs — access log table, filters, pagination. */
  async listLogs(query: LogQuery = {}, signal?: AbortSignal): Promise<Page<AccessLog>> {
    return toPage(
      await request<WirePage<WireLog>>(`/logs${qs(logParams(query))}`, { signal: signal ?? null }),
      toLog,
    );
  },

  /** GET /logs/{log_id} — refresh the selected log before showing its detail. */
  async getLog(id: number): Promise<AccessLog> {
    return toLog(await request<WireLog>(`/logs/${id}`));
  },

  /** GET /logs/export.csv — CSV export button. */
  exportLogsUrl(query: LogQuery = {}): string {
    return `${API_BASE_URL}/logs/export.csv${qs(logParams(query))}`;
  },

  /** GET /stats/daily — monitor stat cards. */
  async dailyStats(date?: string, signal?: AbortSignal): Promise<DailyStats> {
    const w = await request<{
      date: string;
      total_scans: number;
      accepted: number;
      rejected: number;
      avg_response_ms: number;
    }>(`/stats/daily${qs({ date })}`, { signal: signal ?? null });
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
    signal?: AbortSignal,
  ): Promise<Page<WhitelistEntry>> {
    const w = await request<WirePage<WireWhitelist>>(
      `/whitelist${qs({ q: query.q, status: query.status, page: query.page, page_size: query.pageSize })}`,
      { signal: signal ?? null },
    );
    return toPage(w, toWhitelist);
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
  async restoreWhitelist(entry: WhitelistEntry): Promise<WhitelistEntry> {
    return toWhitelist(
      await request<WireWhitelist>("/whitelist", {
        method: "POST",
        body: JSON.stringify({ ...fromWhitelist(entry), id: entry.id }),
      }),
    );
  },

  /** PATCH /whitelist/{id} — edit dialog and the status toggle. */
  async updateWhitelist(
    id: number,
    data: Partial<Omit<WhitelistEntry, "id">>,
  ): Promise<WhitelistEntry> {
    const body: Record<string, unknown> = {};
    if (data.nomorPelat !== undefined) body["nomor_pelat"] = data.nomorPelat;
    if (data.namaPemilik !== undefined) body["nama_pemilik"] = data.namaPemilik;
    if (data.status !== undefined) body["status"] = data.status;
    if (data.catatan !== undefined) body["catatan"] = data.catatan ?? null;
    return toWhitelist(
      await request<WireWhitelist>(`/whitelist/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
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

export interface User {
  id: number;
  username: string;
  role: "admin" | "security_officer";
  active: boolean;
  demo_mode?: boolean;
}
interface WireHealth {
  device_id: string;
  camera_id: string;
  kind: string;
  status: string;
  last_heartbeat?: string | null;
  runtime?: RuntimeState | null;
  runtime_reported_at?: string | null;
}
export interface DeviceHealth {
  deviceId: string;
  cameraId: string;
  kind: string;
  status: string;
  lastHeartbeat?: string | null;
  runtime?: RuntimeState | null;
  runtimeReportedAt?: string | null;
}
export interface RuntimeState {
  state: "starting" | "ready" | "blocked" | "degraded" | "stopped";
  code: string;
  camera_state: "waiting" | "streaming" | "disconnected" | "simulated";
  last_frame_at?: string | null;
  torch_gpu: boolean;
  paddle_gpu: boolean;
}
export interface CurrentPassage {
  id: number;
  cameraId: string;
  status: string;
  startedAt: string;
  inferenceId: number | null;
  failureType: string | null;
  ocrStatus: string | null;
  snapshotUrl: string | null;
  commandStatus: string | null;
  confirmationCount: number | null;
  source: "real" | "simulated" | null;
}
export interface MonitorState {
  checkedAt: string;
  currentPassage: CurrentPassage | null;
  lastResult: InferenceResult | null;
  devices: DeviceHealth[];
}
interface WireMonitor {
  checked_at: string;
  current_passage: {
    id: number;
    camera_id: string;
    status: string;
    started_at: string;
    inference_id: number | null;
    failure_type: string | null;
    ocr_status: string | null;
    snapshot_url: string | null;
    command_status: string | null;
    confirmation_count: number | null;
    recognition_context: { source: "real" | "simulated" } | null;
  } | null;
  last_result: { event: WireEvent; log: WireLog; gate_open: boolean } | null;
  devices: WireHealth[];
}
const toHealth = (w: WireHealth): DeviceHealth => ({
  deviceId: w.device_id,
  cameraId: w.camera_id,
  kind: w.kind,
  status: w.status,
  lastHeartbeat: w.last_heartbeat ?? null,
  runtime: w.runtime ?? null,
  runtimeReportedAt: w.runtime_reported_at ?? null,
});
interface WireFailure {
  id: number;
  camera_id: string;
  failure_type: string;
  timestamp: string;
}
export interface FailureEvent {
  id: number;
  cameraId: string;
  failureType: string;
  timestamp: string;
}
interface WireCommand {
  id: string;
  inference_id: number;
  status: string;
  issued_at: string;
}
export interface GateCommand {
  id: string;
  inferenceId: number;
  status: string;
  issuedAt: string;
}
export interface DeviceRecord {
  id: string;
  kind: string;
  active: boolean;
  api_key?: string;
}
export function snapshotUrl(url: string): string {
  return url.startsWith("/api/v1/") ? `${API_BASE_URL}${url.slice(7)}` : url;
}
