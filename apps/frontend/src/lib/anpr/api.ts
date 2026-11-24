/**
 * HTTP client for the Gerbang OIKN backend (its endpoints are documented by the API at /docs).
 *
 * This is the single place where the backend's snake_case payloads are mapped
 * to the camelCase shapes the UI already uses. Nothing else in the app should
 * call `fetch`. The store uses these functions to read persisted backend data.
 */

import type { DecidedPassage, Decision, Passage, WhitelistEntry } from "./types";

export const API_BASE_URL: string =
  (import.meta.env["VITE_API_BASE_URL"] as string | undefined) ?? "/api/v1";

export type ApiErrorCode =
  | "FORBIDDEN"
  | "CONFLICT"
  | "IDEMPOTENCY_CONFLICT"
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
/* Wire shapes (snake_case, exactly as the API returns them)          */
/* ------------------------------------------------------------------ */

interface WirePassage {
  id: number;
  camera_id: string;
  status: Passage["status"];
  crossed_at: string;
  snapshot_url: string | null;
  confirmed_plate: string | null;
  confidence_ocr: number | null;
  confidence_detection: number | null;
  access_decision: Passage["accessDecision"];
  reason: Passage["reason"];
  owner_name: string | null;
  failure_type: Passage["failureType"];
  unconfirmed_reason: Passage["unconfirmedReason"];
  source: Passage["source"];
  confirmation_count: number | null;
  gate_command_status: string | null;
  passage_latency_ms: number | null;
}

interface WireMonitor {
  checked_at: string;
  current_passage: WirePassage | null;
  last_decided_passage: WirePassage | null;
  devices: WireHealth[];
}

interface WireHealth {
  device_id: string;
  camera_id: string;
  kind: string;
  status: string;
  last_heartbeat?: string | null;
  runtime?: RuntimeState | null;
  runtime_reported_at?: string | null;
  camera_source?: CameraSource | null;
}

interface WireGateCommand {
  id: string;
  passage_id: number;
  status: string;
  issued_at: string;
}

interface WireDailyStats {
  date: string;
  passages: number;
  accepted: number;
  rejected: number;
  average_passage_latency_ms: number | null;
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

/* ------------------------------------------------------------------ */
/* Browser shapes                                                      */
/* ------------------------------------------------------------------ */

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface User {
  id: number;
  username: string;
  role: "admin" | "security_officer";
  active: boolean;
}

/** Where the worker reads the camera from: the recorded gate clip or the NVR's live stream. */
export type CameraSource = "clip" | "nvr" | "webcam";

export interface RuntimeState {
  state: "starting" | "ready" | "blocked" | "degraded" | "stopped";
  code: string;
  camera_state: "waiting" | "streaming" | "disconnected" | "simulated";
  last_frame_at?: string | null;
  torch_gpu: boolean;
  paddle_gpu: boolean;
  /** The camera source the worker reads now, and those it is configured to switch to. */
  camera_source?: CameraSource | null;
  camera_sources?: CameraSource[];
}

export interface DeviceHealth {
  deviceId: string;
  cameraId: string;
  kind: string;
  status: string;
  lastHeartbeat?: string | null;
  runtime?: RuntimeState | null;
  runtimeReportedAt?: string | null;
  /** The camera source chosen for the camera; the worker follows it within a few seconds. */
  cameraSource: CameraSource | null;
}

export interface MonitorState {
  checkedAt: string;
  /** The newest passage, whatever its status. */
  currentPassage: Passage | null;
  /** The newest passage with an access decision; older than the current one after a recognition failure. */
  lastDecidedPassage: DecidedPassage | null;
  devices: DeviceHealth[];
}

export interface GateCommand {
  id: string;
  passageId: number;
  status: string;
  issuedAt: string;
}

/** Today's totals; passages counts every passage, including recognition failures. */
export interface DailyStats {
  date: string;
  passages: number;
  accepted: number;
  rejected: number;
  /** Average passage latency of the day's displayed passages; null when none were displayed. */
  averagePassageLatencyMs: number | null;
}

/* ------------------------------------------------------------------ */
/* Mappers                                                             */
/* ------------------------------------------------------------------ */

const toPassage = (w: WirePassage): Passage => ({
  id: w.id,
  cameraId: w.camera_id,
  status: w.status,
  crossedAt: w.crossed_at,
  snapshotUrl: w.snapshot_url,
  confirmedPlate: w.confirmed_plate,
  confidenceOcr: w.confidence_ocr,
  confidenceDetection: w.confidence_detection,
  accessDecision: w.access_decision,
  reason: w.reason,
  ownerName: w.owner_name,
  failureType: w.failure_type,
  unconfirmedReason: w.unconfirmed_reason,
  source: w.source,
  confirmationCount: w.confirmation_count,
  gateCommandStatus: w.gate_command_status,
  passageLatencyMs: w.passage_latency_ms,
});

const toHealth = (w: WireHealth): DeviceHealth => ({
  deviceId: w.device_id,
  cameraId: w.camera_id,
  kind: w.kind,
  status: w.status,
  lastHeartbeat: w.last_heartbeat ?? null,
  runtime: w.runtime ?? null,
  runtimeReportedAt: w.runtime_reported_at ?? null,
  cameraSource: w.camera_source ?? null,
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

export interface AccessLogQuery {
  /** Part of the confirmed plate or the owner's name. */
  q?: string;
  /** "none" finds the recognition failures, which have no access decision. */
  accessDecision?: Decision | "none";
  dateFrom?: string;
  dateTo?: string;
  sort?: "crossed_at" | "confirmed_plate" | "confidence_ocr" | "passage_latency_ms";
  order?: "asc" | "desc";
  page?: number;
  pageSize?: number;
}

const accessLogParams = (query: AccessLogQuery) => ({
  q: query.q,
  access_decision: query.accessDecision,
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

  /** GET /monitor/current — the current passage and device health, polled every 500 ms. */
  async monitor(signal?: AbortSignal): Promise<MonitorState> {
    const w = await request<WireMonitor>("/monitor/current", { signal: signal ?? null });
    return {
      checkedAt: w.checked_at,
      currentPassage: w.current_passage ? toPassage(w.current_passage) : null,
      lastDecidedPassage: w.last_decided_passage
        ? (toPassage(w.last_decided_passage) as DecidedPassage)
        : null,
      devices: w.devices.map(toHealth),
    };
  },

  /** GET /cameras/{id}/live-frame — the worker's latest annotated frame, or null while it sends none. */
  async liveFrame(cameraId: string, signal?: AbortSignal): Promise<Blob | null> {
    let response: Response;
    try {
      response = await fetch(`${API_BASE_URL}/cameras/${encodeURIComponent(cameraId)}/live-frame`, {
        credentials: "include",
        cache: "no-store",
        signal: signal ?? null,
      });
    } catch {
      throw new ApiError("NETWORK_ERROR", "Tidak dapat terhubung ke server", 0);
    }
    if (response.status === 404) return null;
    if (!response.ok)
      throw new ApiError("INTERNAL_ERROR", "Video langsung tidak dapat dimuat", response.status);
    return response.blob();
  },

  /** GET /recognition-failures — passages that need manual handling, newest first. */
  recognitionFailures: async (signal?: AbortSignal): Promise<Passage[]> =>
    (await request<WirePassage[]>("/recognition-failures", { signal: signal ?? null })).map(
      toPassage,
    ),

  /** GET /gate-commands — the newest gate commands, each for an accepted passage. */
  gateCommands: async (signal?: AbortSignal): Promise<GateCommand[]> =>
    (await request<WireGateCommand[]>("/gate-commands", { signal: signal ?? null })).map((w) => ({
      id: w.id,
      passageId: w.passage_id,
      status: w.status,
      issuedAt: w.issued_at,
    })),

  /** POST /passages/{id}/displayed — ends the passage latency when its access decision is shown. */
  markPassageDisplayed: (passageId: number) =>
    request<void>(`/passages/${passageId}/displayed`, { method: "POST" }),

  /** GET /passages — the access log: passages with an access decision or a recognition failure. */
  async accessLog(query: AccessLogQuery = {}, signal?: AbortSignal): Promise<Page<Passage>> {
    return toPage(
      await request<WirePage<WirePassage>>(`/passages${qs(accessLogParams(query))}`, {
        signal: signal ?? null,
      }),
      toPassage,
    );
  },

  /** GET /passages/{id} — refresh the selected passage before showing its detail. */
  async passage(id: number): Promise<Passage> {
    return toPassage(await request<WirePassage>(`/passages/${id}`));
  },

  /** GET /stats/daily — today's passages, rejections and average passage latency. */
  async dailyStats(date?: string, signal?: AbortSignal): Promise<DailyStats> {
    const w = await request<WireDailyStats>(`/stats/daily${qs({ date })}`, {
      signal: signal ?? null,
    });
    return {
      date: w.date,
      passages: w.passages,
      accepted: w.accepted,
      rejected: w.rejected,
      averagePassageLatencyMs: w.average_passage_latency_ms,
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
};

export function snapshotUrl(url: string): string {
  return url.startsWith("/api/v1/") ? `${API_BASE_URL}${url.slice(7)}` : url;
}
