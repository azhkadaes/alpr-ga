# Gerbang OIKN — API Contract (v1.1)

Kontrak antara frontend (TanStack Start) dan backend Python (FastAPI direkomendasikan).
Semua endpoint di bawah prefix `/api/v1`. Format: JSON, UTF-8. Waktu: ISO 8601 UTC (`2026-09-18T05:28:00Z`).

Base URL frontend dibaca dari env `VITE_API_BASE_URL` (mis. `http://192.168.1.10:8000/api/v1`).

---

## 1. Peta UI → data backend

### Halaman `/` — Inference Monitor

| Elemen UI | Butuh dari backend | Endpoint |
| --- | --- | --- |
| Perlintasan saat ini dan hasil lengkap terakhir | status perlintasan terbaru, bukti, readiness dan hasil sebelumnya | `GET /monitor/current` |
| Label pelat dan confidence OCR/deteksi | `plate`, `confidence_ocr`, `confidence_detection` | sama |
| Kartu Hasil Inferensi (pelat, confidence OCR/deteksi, inference id, latency, pemilik) | `last_result`, dilabeli sebagai hasil sebelumnya bila berbeda dari perlintasan saat ini | sama |
| Kartu Status Keputusan Akses (Diterima/Ditolak + alasan) | `decision`, `reason` | sama |
| Statistik hari ini (total scan, ditolak, rata-rata latency) | agregat harian | `GET /stats/daily` |
| Daftar Aktivitas Terkini (6 log terakhir) | log terbaru | `GET /logs?page_size=6` |
| Tombol **Simulasi Scan** (hanya mode demo) | kirim event sintetis lewat pipeline keputusan yang sama | `POST /demo/inferences` |
| Tombol **Reset data demo** | hapus data demo | `POST /demo/reset` (opsional, khusus mode demo) |

### Halaman `/logs` — Log Akses

| Elemen UI | Butuh dari backend | Endpoint |
| --- | --- | --- |
| Tabel log + pagination + jumlah entri | daftar log terpaginasi | `GET /logs` |
| Pencarian pelat/pemilik | param `q` | `GET /logs?q=` |
| Filter keputusan | param `decision` | `GET /logs?decision=Diterima` |
| Filter rentang tanggal | `date_from`, `date_to` | `GET /logs?date_from=&date_to=` |
| Sorting kolom (waktu, pelat, confidence, latency) | `sort`, `order` | `GET /logs?sort=timestamp&order=desc` |
| Ekspor CSV | CSV sesuai filter aktif | `GET /logs/export.csv` (params sama) |
| Detail log (drawer), dimuat saat baris dipilih | satu log | `GET /logs/{log_id}` |

### Halaman `/whitelist` — Whitelist Kendaraan

| Elemen UI | Butuh dari backend | Endpoint |
| --- | --- | --- |
| Statistik (total / aktif / nonaktif) | dihitung dari entri whitelist yang dimuat | client-side |
| Tabel, pencarian, dan pagination | semua entri, dimuat per halaman API lalu difilter/dipaginasi di UI | `GET /whitelist?page={page}&page_size=100` (diulang sampai semua entri termuat) |
| Tombol **Tambah Kendaraan** | buat entri | `POST /whitelist` |
| Tombol **Edit** | ubah entri | `PATCH /whitelist/{id}` |
| Toggle **Status aktif/nonaktif** | ubah status | `PATCH /whitelist/{id}` body `{"status": false}` |
| Tombol **Hapus** (+ Undo) | hapus / kembalikan | `DELETE /whitelist/{id}`, undo = `POST /whitelist` dengan `id` lama |
| Validasi duplikat pelat | 409 dari server | `POST/PATCH` → `409 PLATE_DUPLICATE` |

`GET /whitelist/stats` tetap tersedia untuk konsumen API lain, tetapi halaman
dashboard saat ini tidak memanggilnya. Halaman whitelist juga tidak mengirim
parameter `q`, `sort`, atau `order`; pencarian dan pagination dilakukan setelah
semua entri dimuat.

---

## 2. Model data

```python
# schemas.py  (Pydantic v2)
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

Decision = Literal["Diterima", "Ditolak"]
DecisionReason = Literal[
    "WHITELIST_MATCH", "PLATE_NOT_REGISTERED", "ENTRY_DISABLED", "LOW_CONFIDENCE"
]

class InferenceEventIn(BaseModel):
    detection_id: int
    plate: str = Field(min_length=2, max_length=15)
    confidence_ocr: float = Field(ge=0, le=1)
    confidence_detection: float = Field(ge=0, le=1)
    timestamp: datetime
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
```

**Konvensi:** backend memakai `snake_case`; frontend memetakannya ke `camelCase`
di satu tempat saja (`src/lib/anpr/api.ts`). Jangan ubah nama field di UI.

---

## 3. Endpoint

### 3.1 Detection and inference submission

The worker first opens a detection. Its `client_event_id` is a stable retry key
scoped to that worker and is stored only on `detections`.

`POST /detections/start` request:
```json
{
  "client_event_id": "worker-01-20260918-000421",
  "camera_id": "CAM-01",
  "recognition_context": {
    "track_id": "42", "vehicle_class": "truk", "source": "real",
    "triggered_at": "2026-09-18T05:28:00Z", "selected_frame_id": "frame-2",
    "readings": [
      {"frame_id": "frame-1", "timestamp": "2026-09-18T05:27:59.800Z", "plate": "KT1234US", "confidence_ocr": 0.94, "confidence_detection": 0.97},
      {"frame_id": "frame-2", "timestamp": "2026-09-18T05:28:00Z", "plate": "KT 1234 US", "confidence_ocr": 0.95, "confidence_detection": 0.97}
    ]
  }
}
```

Response `201`: `{"detection_id": 421, "status": "processing"}`. Repeating a
start request with the same device and `client_event_id` returns the same row.
Changing its recognition context returns `409 IDEMPOTENCY_CONFLICT`. Context
allows at most six readings, distinct frame IDs and distinct capture timestamps;
readings cannot follow `triggered_at`. Inference submission requires two matching
normalized plate readings with a unique leading vote and a selected reading
whose timestamp and both confidence values exactly match the outcome (float
tolerance 1e-6). Otherwise it returns `422 INSUFFICIENT_CONFIRMATION` and cannot
authorize access. `source=simulated` requires server demo mode. Only the
server-owned dashboard simulation path can bypass frame confirmation.

The worker may upload its selected frame before submitting the outcome:

```text
POST /detections/{detection_id}/snapshot
Content-Type: image/jpeg
```

The upload response contains `snapshot_id`, a display `snapshot_url`, and
`expires_at`. The URL is derived by the API; it is not stored in the event row.

`POST /inferences` request:
```json
{
  "detection_id": 421,
  "plate": "KT 1234 US",
  "confidence_ocr": 0.95,
  "confidence_detection": 0.97,
  "timestamp": "2026-09-18T05:28:00Z",
  "response_ms": 312,
  "raw_ocr_text": "KT 1234 US",
  "model_version": "alpr-2026-09",
  "detection_threshold": 0.25
}
```

Auth: `X-Device-Key: <worker-key>`. Retrying the exact same outcome for one
detection returns its original result; conflicting content returns `409`.

Response `201`:
```json
{
  "event": { "id": 421, "plate": "KT 1234 US", "confidence_ocr": 0.95, "confidence_detection": 0.97,
             "timestamp": "2026-09-18T05:28:00Z", "camera_id": "CAM-01",
             "snapshot_url": "/api/v1/snapshots/11111111-2222-3333-4444-555555555555", "response_ms": 312 },
  "log": { "id": 1288, "inference_id": 421, "plate": "KT 1234 US", "confidence_ocr": 0.95,
           "confidence_detection": 0.97, "whitelist_verified": true, "owner_name": "Budi Santoso",
           "decision": "Diterima", "reason": "WHITELIST_MATCH", "response_ms": 312,
           "timestamp": "2026-09-18T05:28:00Z", "camera_id": "CAM-01",
           "snapshot_url": "/api/v1/snapshots/11111111-2222-3333-4444-555555555555" },
  "gate_open": true
}
```

### 3.2 `GET /inferences/latest`
Response `200`: objek sama seperti di atas, atau `204` bila belum ada event.

### 3.3 `GET /logs`
Query: `q`, `decision` (`Diterima|Ditolak`), `date_from` (YYYY-MM-DD), `date_to`,
`sort` (`timestamp|plate|confidence_ocr|response_ms`), `order` (`asc|desc`),
`page` (default 1), `page_size` (default 10, max 100).

Response `200`:
```json
{ "items": [ /* AccessLog[] */ ], "total": 248, "page": 1, "page_size": 10 }
```

### 3.4 `GET /logs/{log_id}` → `AccessLog` atau `404`.

### 3.5 `GET /logs/export.csv`
Query sama dengan 3.4 (tanpa paginasi). Response `text/csv`, header kolom:
`id,inference_id,timestamp,plate,owner,confidence_ocr,confidence_detection,whitelist_verified,decision,reason,response_ms,camera_id`

### 3.6 `GET /stats/daily?date=YYYY-MM-DD`
```json
{ "date": "2026-09-18", "total_scans": 84, "accepted": 71, "rejected": 13, "avg_response_ms": 298 }
```

### 3.7 `GET /whitelist`
Query: `q`, `status` (`true|false`), `sort` (`nomor_pelat|nama_pemilik|id`), `order`, `page`, `page_size`.
```json
{ "items": [ /* WhitelistEntry[] */ ], "total": 42, "page": 1, "page_size": 20 }
```

### 3.8 `GET /whitelist/stats`
```json
{ "total": 42, "aktif": 39, "nonaktif": 3 }
```

### 3.9 `POST /whitelist` → `201 WhitelistEntry`
Body `WhitelistEntryIn`. Pelat dinormalisasi server-side (uppercase, spasi tunggal).
Duplikat berdasarkan `plate_key` → `409`.

### 3.10 `PATCH /whitelist/{id}` → `200 WhitelistEntry`
Body parsial (`nomor_pelat`, `nama_pemilik`, `status`, `catatan`).

### 3.11 `DELETE /whitelist/{id}` → `204`.

### 3.12 `POST /demo/reset` → `204` (hanya aktif saat `DEMO_MODE=true`).

---

## 4. Aturan keputusan (otoritatif di backend)

Urutan evaluasi hanya di `apps/backend/app/services/inference/decision.py`:

1. `confidence_ocr < 0.70` → **Ditolak**, `LOW_CONFIDENCE`
2. pelat tidak ada di whitelist → **Ditolak**, `PLATE_NOT_REGISTERED`
3. pelat ada tetapi `status = false` → **Ditolak**, `ENTRY_DISABLED`
4. selain itu → **Diterima**, `WHITELIST_MATCH`

Tampilan pelat: `plate.strip().upper()` + spasi berulang jadi satu spasi.
Kunci pencocokan internal `plate_key` menghapus seluruh spasi dari bentuk itu,
sehingga `KT 1234 US` dan `KT1234US` merujuk entri whitelist yang sama.
`raw_ocr_text` tetap disimpan; karakter ambigu tidak dikoreksi otomatis untuk
memberikan akses. `plate_key` tersimpan di backend dan tidak mengubah bentuk
respons sukses `event`, `log`, `gate_open`.
Format pelat Indonesia: `^[A-Z]{1,2}\s?\d{1,4}\s?[A-Z]{0,3}$`.

---

## 5. Error

Semua error memakai bentuk yang sama sehingga frontend bisa menampilkan pesan konsisten:

```json
{ "error": { "code": "PLATE_DUPLICATE", "message": "Nomor pelat sudah terdaftar", "field": "nomor_pelat" } }
```

| HTTP | code | Kapan |
| --- | --- | --- |
| 400 | `VALIDATION_ERROR` | body/param tidak valid (`field` menunjuk kolom) |
| 401 | `UNAUTHORIZED` | token/`X-Device-Key` salah |
| 404 | `NOT_FOUND` | id tidak ditemukan |
| 409 | `PLATE_DUPLICATE` | pelat sudah ada di whitelist |
| 422 | `INVALID_PLATE_FORMAT` | pelat tidak sesuai pola |
| 429 | `RATE_LIMITED` | terlalu banyak request perangkat |
| 500 | `INTERNAL_ERROR` | kesalahan server |

---

## 6. Auth & CORS

- Perangkat ANPR: `X-Device-Key` (kunci per kamera, disimpan di server).
- Aplikasi web: opaque server-side session dalam cookie `HttpOnly`, `SameSite=Strict`, dan `Secure` pada production.
- Perangkat inferensi dan controller memakai kredensial berbeda dalam `X-Device-Key`.
- CORS: hanya origin frontend terkonfigurasi, dengan credentials untuk session dashboard.

---

## 7. Contoh kerangka FastAPI

```python
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Gerbang OIKN API", version="1.0.0", root_path="/api/v1")
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN],
                   allow_methods=["*"], allow_headers=["*"])

@app.post("/inferences", status_code=201)
def create_inference(payload: InferenceEventIn, x_device_key: str = Header(...)):
    verify_device(x_device_key)
    event = repo.save_event(payload)
    log = repo.save_log(evaluate(event, repo.list_whitelist()))
    return {"event": event, "log": log, "gate_open": log.decision == "Diterima"}

@app.get("/logs")
def list_logs(q: str | None = None, decision: str | None = None,
              page: int = 1, page_size: int = Query(10, le=100)):
    return repo.query_logs(q, decision, page, page_size)
```

---

## 8. Checklist kesiapan frontend

- Semua tipe data UI sudah terpusat di `src/lib/anpr/types.ts` (cerminan bagian 2).
- Semua pemanggilan data melewati satu klien di `src/lib/anpr/api.ts` (mapping snake_case ↔ camelCase, penanganan error seragam).
- Store `src/lib/anpr/store.tsx` mengoordinasikan session, API, dan polling REST; MySQL adalah sumber data.
- UI hanya menampilkan `decision`/`reason` dari server dan tidak membuat keputusan akses lokal.

---

## 9. Addendum v1.1

Successful `POST /inferences` remains backward compatible: the top-level fields
are exactly `event`, `log`, and `gate_open`. `gate_open=true` means the decision
permits an opening command. It is not proof that a controller acknowledged or
executed it. The worker uses a stable `client_event_id` when opening a detection.
The database-generated `detection_id` then links the optional snapshot to one
inference result or one failure. Repeated identical outcome submissions return
the original result; changed content for that detection returns `409`.

`raw_ocr_text` preserves recognizer output before normalization. `plate` is the
normalized value used for validation and matching. `detection_threshold`
records the plate detector threshold used for the observation. These provenance
fields are stored without changing the frozen successful response shape.

### Dashboard authentication

```text
POST /auth/login       body: username, password
POST /auth/logout
GET  /auth/me
```

Accounts have `role: "admin" | "security_officer"`, returned by login and
`GET /auth/me`. Both roles can view monitoring, logs, whitelist data, snapshots,
failures, and controller status. Only Admin can create/update/delete whitelist
entries, manage accounts/devices, or run/reset dashboard demo data. Unauthorized
role access returns the existing `403 FORBIDDEN` error envelope.

`POST /users` accepts an optional `role` (default `security_officer`).
`PATCH /users/{id}` accepts `role`; changing an account revokes its sessions.
An Admin cannot disable or demote their current account. Role changes are
serialized to prevent concurrent administrators demoting each other. Device
credentials remain separate from human roles.

Migration `0008` gives existing accounts `security_officer` because migration
`0006` discarded prior role assignments. Explicitly assign an administrator via
the local CLI before restarting the upgraded API. See `docs/THESIS_ALIGNMENT.md`.

### Worker communication and failures

```text
POST /detections/start
POST /detections/{detection_id}/snapshot
POST /inferences
POST /inference-failures
POST /devices/{device_id}/heartbeat
GET  /devices/health
GET  /worker/config
```

The authenticated worker determines camera identity; arbitrary submitted camera
identity is not trusted. Supported failures are `DETECTION_FAILED`, `OCR_FAILED`,
`OCR_LOW_CONFIDENCE`, `INVALID_RESULT`, `WORKER_TIMEOUT`, and `PUBLISH_FAILED`.
A failure produces a manual-verification alert and never creates granted access.
The five-second event timeout begins only after `/detections/start`; a quiet feed
is not a communication failure. A worker is stale after 30 seconds without a
heartbeat.

Heartbeats may include a strict `runtime` object with `state` (`starting`,
`ready`, `blocked`, `degraded`, `stopped`), a diagnostic `code`, `camera_state`,
optional `last_frame_at`, and `torch_gpu`/`paddle_gpu` booleans. Worker-only device
credentials scope runtime updates and configuration reads to the assigned
camera. Device health returns runtime and `runtime_reported_at` separately from
connectivity. A recent heartbeat is not proof that models, GPU or camera work.

The unprefixed `GET /health/live` confirms the API process responds. The
unprefixed `GET /health/ready` also checks MySQL connectivity. These operational
endpoints do not expose ALPR records.

### Snapshots

```text
POST /detections/{detection_id}/snapshot
GET  /snapshots/{snapshot_id}
```

The snapshot is attached to its detection. The file is kept in configured local
storage; MySQL stores its metadata and the detection's nullable `snapshot_id`
foreign key. Responses derive the authenticated API URL. Filesystem paths are
never returned. Snapshot reads require a dashboard session. After 365 days the
file expires while the event remains in access history.

### Gate controller

```text
GET  /gate-commands/pending
POST /gate-commands/{command_id}/ack
```

The controller authenticates with a controller-only device key. Command states
are `issued`, `delivered`, `acknowledged`, `executed`, `expired`, and `failed`.
Commands are short-lived and tied to one accepted access log. Acknowledgement and
execution transitions are idempotent; pending polling cannot redeliver a command
after acknowledgement or expiry.

### Dashboard refresh

`GET /monitor/current` requires a dashboard session and returns `checked_at`,
`current_passage`, `last_result`, and `devices`. `current_passage` contains the
newest detection's ID, camera, start time, status, inference ID, failure type,
OCR status, snapshot URL, recognition context, confirmation count and command
status. No detection means null. Historical records have null context and null
confirmation count; migration `0009` does not invent proof. `last_result` retains
the established `event`, `log`, `gate_open` shape and may belong to an earlier
crossing. The UI labels it accordingly when the newest passage failed.

Visible pages poll this endpoint every 500 ms without overlapping reads.
Logs/statistics/failures/commands refresh independently every 5 seconds and
whitelist every 30 seconds. Hidden pages abort reads and resume immediately
when visible. Expired sessions clear caches; aborted/obsolete responses cannot
overwrite newer data. Partial-section failures retain their previous values
and expose retries. The database does not persist audit/stream-event records.
