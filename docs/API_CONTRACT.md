# Gerbang OIKN — API Contract (v1)

Kontrak antara frontend (TanStack Start) dan backend Python (FastAPI direkomendasikan).
Semua endpoint di bawah prefix `/api/v1`. Format: JSON, UTF-8. Waktu: ISO 8601 UTC (`2026-09-18T05:28:00Z`).

Base URL frontend dibaca dari env `VITE_API_BASE_URL` (mis. `http://192.168.1.10:8000/api/v1`).

---

## 1. Peta UI → data backend

### Halaman `/` — Inference Monitor

| Elemen UI | Butuh dari backend | Endpoint |
| --- | --- | --- |
| Panel Live Feed (snapshot, `cameraId`, resolusi, waktu) | event inferensi terakhir | `GET /inferences/latest` atau stream `GET /inferences/stream` |
| Bounding box + label pelat & confidence deteksi | `plate`, `confidence_detection`, (opsional `bbox`) | sama |
| Kartu Hasil Inferensi (pelat, confidence OCR/deteksi, inference id, latency, pemilik) | event + hasil evaluasi | sama |
| Kartu Status Keputusan Akses (Diterima/Ditolak + alasan) | `decision`, `reason` | sama |
| Statistik hari ini (total scan, ditolak, rata-rata latency) | agregat harian | `GET /stats/daily` |
| Daftar Aktivitas Terkini (6 log terakhir) | log terbaru | `GET /logs?limit=6` |
| Tombol **Simulasi Scan** | kirim event sintetis lewat pipeline yang sama | `POST /inferences` |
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
| Detail log (drawer): snapshot, confidence, whitelist, latency, kamera | satu log | `GET /logs/{log_id}` |

### Halaman `/whitelist` — Whitelist Kendaraan

| Elemen UI | Butuh dari backend | Endpoint |
| --- | --- | --- |
| Statistik (total / aktif / nonaktif) | agregat | `GET /whitelist/stats` |
| Tabel + pencarian + sorting | daftar | `GET /whitelist?q=&sort=&order=` |
| Tombol **Tambah Kendaraan** | buat entri | `POST /whitelist` |
| Tombol **Edit** | ubah entri | `PATCH /whitelist/{id}` |
| Toggle **Status aktif/nonaktif** | ubah status | `PATCH /whitelist/{id}` body `{"status": false}` |
| Tombol **Hapus** (+ Undo) | hapus / kembalikan | `DELETE /whitelist/{id}`, undo = `POST /whitelist` dengan `id` lama |
| Validasi duplikat pelat | 409 dari server | `POST/PATCH` → `409 PLATE_DUPLICATE` |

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
```

**Konvensi:** backend memakai `snake_case`; frontend memetakannya ke `camelCase`
di satu tempat saja (`src/lib/anpr/api.ts`). Jangan ubah nama field di UI.

---

## 3. Endpoint

### 3.1 `POST /inferences` — perangkat ANPR mengirim hasil deteksi

Auth: header `X-Device-Key: <kunci perangkat>`.

Request:
```json
{
  "plate": "KT 1234 US",
  "confidence_ocr": 0.95,
  "confidence_detection": 0.97,
  "timestamp": "2026-09-18T05:28:00Z",
  "camera_id": "CAM-01",
  "snapshot_url": "https://cdn.example/frames/abc.jpg",
  "response_ms": 312
}
```

Response `201`:
```json
{
  "event": { "id": 421, "plate": "KT 1234 US", "confidence_ocr": 0.95, "confidence_detection": 0.97,
             "timestamp": "2026-09-18T05:28:00Z", "camera_id": "CAM-01",
             "snapshot_url": "https://cdn.example/frames/abc.jpg", "response_ms": 312 },
  "log": { "id": 1288, "inference_id": 421, "plate": "KT 1234 US", "confidence_ocr": 0.95,
           "confidence_detection": 0.97, "whitelist_verified": true, "owner_name": "Budi Santoso",
           "decision": "Diterima", "reason": "WHITELIST_MATCH", "response_ms": 312,
           "timestamp": "2026-09-18T05:28:00Z", "camera_id": "CAM-01",
           "snapshot_url": "https://cdn.example/frames/abc.jpg" },
  "gate_open": true
}
```

### 3.2 `GET /inferences/latest`
Response `200`: objek sama seperti di atas, atau `204` bila belum ada event.

### 3.3 `GET /inferences/stream` (opsional, realtime)
Server-Sent Events. Tiap pesan: `event: inference` dengan `data:` berisi payload 3.1.
Frontend akan memakai polling `GET /inferences/latest` bila stream tidak tersedia.

### 3.4 `GET /logs`
Query: `q`, `decision` (`Diterima|Ditolak`), `date_from` (YYYY-MM-DD), `date_to`,
`sort` (`timestamp|plate|confidence_ocr|response_ms`), `order` (`asc|desc`),
`page` (default 1), `page_size` (default 10, max 100).

Response `200`:
```json
{ "items": [ /* AccessLog[] */ ], "total": 248, "page": 1, "page_size": 10 }
```

### 3.5 `GET /logs/{log_id}` → `AccessLog` atau `404`.

### 3.6 `GET /logs/export.csv`
Query sama dengan 3.4 (tanpa paginasi). Response `text/csv`, header kolom:
`id,inference_id,timestamp,plate,owner,confidence_ocr,confidence_detection,whitelist_verified,decision,reason,response_ms,camera_id`

### 3.7 `GET /stats/daily?date=YYYY-MM-DD`
```json
{ "date": "2026-09-18", "total_scans": 84, "accepted": 71, "rejected": 13, "avg_response_ms": 298 }
```

### 3.8 `GET /whitelist`
Query: `q`, `status` (`true|false`), `sort` (`nomor_pelat|nama_pemilik|id`), `order`, `page`, `page_size`.
```json
{ "items": [ /* WhitelistEntry[] */ ], "total": 42, "page": 1, "page_size": 20 }
```

### 3.9 `GET /whitelist/stats`
```json
{ "total": 42, "aktif": 39, "nonaktif": 3 }
```

### 3.10 `POST /whitelist` → `201 WhitelistEntry`
Body `WhitelistEntryIn`. Pelat dinormalisasi server-side (uppercase, spasi tunggal).
Duplikat → `409`.

### 3.11 `PATCH /whitelist/{id}` → `200 WhitelistEntry`
Body parsial (`nomor_pelat`, `nama_pemilik`, `status`, `catatan`).

### 3.12 `DELETE /whitelist/{id}` → `204`.

### 3.13 `POST /demo/reset` → `204` (hanya aktif saat `DEMO_MODE=true`).

---

## 4. Aturan keputusan (wajib identik dengan frontend)

Urutan evaluasi di `evaluate.py`, cerminan `src/lib/anpr/evaluate.ts`:

1. `confidence_ocr < 0.70` → **Ditolak**, `LOW_CONFIDENCE`
2. pelat tidak ada di whitelist → **Ditolak**, `PLATE_NOT_REGISTERED`
3. pelat ada tetapi `status = false` → **Ditolak**, `ENTRY_DISABLED`
4. selain itu → **Diterima**, `WHITELIST_MATCH`

Normalisasi pelat: `plate.strip().upper()` + spasi berulang jadi satu spasi.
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
- Aplikasi web: `Authorization: Bearer <token>` bila autentikasi operator diaktifkan; tanpa itu, batasi CORS ke origin aplikasi.
- CORS: izinkan origin frontend, method `GET, POST, PATCH, DELETE, OPTIONS`, header `Content-Type, Authorization, X-Device-Key`.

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
- Store `src/lib/anpr/store.tsx` adalah satu-satunya tempat sumber data; ganti isinya dengan pemanggilan `api.ts` tanpa menyentuh komponen.
- Aturan keputusan hanya ada di `evaluate.ts`; setelah backend aktif, UI cukup menampilkan `decision`/`reason` dari server.
