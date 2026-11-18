import type { DeviceHealth } from "./api";

const runtimeLabels: Record<string, string> = {
  STARTING: "Menyiapkan model",
  READY: "Model GPU siap",
  SIMULATED: "Mode simulasi",
  MODELS_MISSING: "Model YOLO belum tersedia",
  MODEL_CLASSES_INVALID: "Kelas model tidak sesuai",
  MODEL_VERSION_INVALID: "Versi model belum dikonfigurasi",
  GPU_UNAVAILABLE: "GPU belum dapat digunakan",
  DEPENDENCIES_MISSING: "Perangkat lunak inferensi belum lengkap",
  OCR_MODELS_MISSING: "Model PaddleOCR belum tersedia",
  OCR_INITIALIZATION_FAILED: "PaddleOCR gagal disiapkan",
  CAMERA_CONFIG_MISSING: "Kamera atau garis pendekatan belum dikonfigurasi",
  CAMERA_DISCONNECTED: "Gambar kamera terputus",
  INFERENCE_FAILED: "Pemrosesan perlu diperiksa",
  STOPPED: "Worker dihentikan",
};

export function runtimeLabel(device: DeviceHealth): string {
  if (device.status !== "online") return "Worker terputus";
  if (!device.runtime) return "Kesiapan model belum dilaporkan";
  if (device.runtime.code === "READY" && !(device.runtime.torch_gpu && device.runtime.paddle_gpu))
    return "Kesiapan GPU perlu diperiksa";
  return runtimeLabels[device.runtime.code] ?? "Worker perlu diperiksa";
}

export function failureLabel(type: string | null, ocrStatus?: string | null): string {
  if (ocrStatus === "insufficient_confirmation") return "Belum ada dua pembacaan pelat yang cocok.";
  if (ocrStatus === "ambiguous_plate") return "Pembacaan pelat saling bertentangan.";
  return (
    (
      {
        DETECTION_FAILED: "Pelat belum berhasil ditemukan.",
        OCR_FAILED: "Teks pelat belum dapat dibaca dengan jelas.",
        OCR_LOW_CONFIDENCE: "Keyakinan pembacaan pelat belum memenuhi batas.",
        WORKER_TIMEOUT: "Batas waktu pemrosesan terlampaui.",
        PUBLISH_FAILED: "Hasil belum berhasil dikirim ke server.",
        INVALID_RESULT: "Hasil belum cukup untuk keputusan otomatis.",
      } as Record<string, string>
    )[type ?? ""] ?? "Perlintasan memerlukan pemeriksaan manual."
  );
}

export function passageLabel(status: string): string {
  return (
    (
      {
        processing: "Sedang diproses",
        completed: "Pemrosesan selesai",
        failed: "Perlu verifikasi manual",
        timed_out: "Waktu pemrosesan habis",
        duplicate: "Perlintasan sudah diproses",
      } as Record<string, string>
    )[status] ?? "Status belum tersedia"
  );
}
