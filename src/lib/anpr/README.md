# ANPR module — kontrak data & integrasi

Modul ini memisahkan logika keputusan gerbang dari UI, sehingga integrasi
perangkat ANPR (kamera / edge device) nanti tidak mengubah tampilan sama sekali.

## Isi

| File | Fungsi |
| --- | --- |
| `types.ts` | Kontrak data: `InferenceEvent`, `WhitelistEntry`, `AccessLog`, ambang batas confidence. |
| `evaluate.ts` | `evaluateInference(event, whitelist)` — satu-satunya sumber keputusan akses. Pure function. |
| `store.tsx` | Penyimpanan sementara (React context + `localStorage`). Ini satu-satunya bagian yang perlu diganti saat pindah ke database. |
| `api.ts` | Klien HTTP ke backend Python. Satu-satunya tempat `fetch` dan pemetaan `snake_case` ↔ `camelCase`. |
| `seed.ts` | Data demo. |

Kontrak lengkap (semua endpoint, error, dan peta UI → data) ada di
[`docs/API_CONTRACT.md`](../../../docs/API_CONTRACT.md).

## Payload yang dikirim perangkat

```jsonc
POST /api/public/inference
{
  "plate": "KT 1234 US",
  "confidenceOcr": 0.95,          // 0..1
  "confidenceDetection": 0.97,    // 0..1
  "timestamp": "2026-08-31T09:12:04.000Z",
  "cameraId": "CAM-01",
  "snapshotUrl": "https://.../frame.jpg",
  "responseMs": 312
}
```

Respons yang direncanakan:

```jsonc
{ "decision": "Diterima", "reason": "WHITELIST_MATCH", "logId": 128 }
```

## Aturan keputusan (berlaku sekarang dan nanti)

1. `confidenceOcr < 0.70` → **Ditolak** (`LOW_CONFIDENCE`).
2. Pelat tidak ada di whitelist → **Ditolak** (`PLATE_NOT_REGISTERED`).
3. Pelat ada tapi `status = false` → **Ditolak** (`ENTRY_DISABLED`).
4. Selain itu → **Diterima** (`WHITELIST_MATCH`).

## Langkah integrasi ke backend Python

1. Implementasikan endpoint sesuai `docs/API_CONTRACT.md` (FastAPI direkomendasikan).
2. Set `VITE_API_BASE_URL` di environment frontend, mis. `http://192.168.1.10:8000/api/v1`.
3. Ganti isi `store.tsx` agar memanggil fungsi di `api.ts` (`api.latestInference`,
   `api.listLogs`, `api.listWhitelist`, dst.) sebagai pengganti `localStorage`.
4. Salin aturan `evaluate.ts` ke `evaluate.py` persis — keputusan akhir berasal dari server.

UI tidak perlu diubah karena semua halaman hanya membaca dari `useAnpr()`.
