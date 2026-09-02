# ANPR module — kontrak data & integrasi

Modul ini memisahkan logika keputusan gerbang dari UI, sehingga integrasi
perangkat ANPR (kamera / edge device) nanti tidak mengubah tampilan sama sekali.

## Isi

| File | Fungsi |
| --- | --- |
| `types.ts` | Kontrak data: `InferenceEvent`, `WhitelistEntry`, `AccessLog`, ambang batas confidence. |
| `evaluate.ts` | `evaluateInference(event, whitelist)` — satu-satunya sumber keputusan akses. Pure function. |
| `store.tsx` | Penyimpanan sementara (React context + `localStorage`). Ini satu-satunya bagian yang perlu diganti saat pindah ke database. |
| `seed.ts` | Data demo. |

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

## Langkah integrasi nanti

1. Buat `src/routes/api/public/inference.ts` dengan handler `POST`.
2. Validasi body dengan Zod sesuai `InferenceEventInput`, verifikasi signature/API key perangkat.
3. Panggil `evaluateInference()` yang sama, simpan `result.log`.
4. Ganti backing `store.tsx` dari `localStorage` ke database + realtime.

UI tidak perlu diubah karena semua halaman hanya membaca dari `useAnpr()`.
