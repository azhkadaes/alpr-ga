import type { DeviceHealth } from "./api";
import { percent } from "../format";
import type { Passage, RecognitionFailureType } from "./types";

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

/** Why a recognition failure needs manual handling; a low-confidence one names the plate that was read. */
export function failureLabel(passage: Passage): string {
  const { failureType, unconfirmedReason, confirmedPlate, confidenceOcr } = passage;
  if (failureType === "LOW_CONFIDENCE" && confirmedPlate !== null && confidenceOcr !== null)
    return `Keyakinan pembacaan pelat ${confirmedPlate} (${percent(confidenceOcr)}) di bawah ambang batas.`;
  if (unconfirmedReason === "insufficient_confirmation")
    return "Belum ada dua pembacaan pelat yang cocok.";
  if (unconfirmedReason === "ambiguous_plate") return "Pembacaan pelat saling bertentangan.";
  if (unconfirmedReason === "no_acceptable_candidate")
    return "Tidak ada pembacaan pelat yang cukup jelas.";
  if (!failureType) return "Perlintasan memerlukan pemeriksaan manual.";
  return (
    {
      NO_PLATE_FOUND: "Pelat tidak ditemukan pada kendaraan.",
      PLATE_UNREADABLE: "Teks pelat belum dapat dibaca dengan jelas.",
      LOW_CONFIDENCE: "Keyakinan pembacaan pelat di bawah ambang batas.",
      TIMED_OUT: "Batas waktu pemrosesan terlampaui.",
    } satisfies Record<RecognitionFailureType, string>
  )[failureType];
}

/** What the access log shows beside a passage's plate: the owner, or why it needs manual handling. */
export function ownerOrFailureLabel(passage: Passage): string {
  if (passage.accessDecision === null) return failureLabel(passage);
  return passage.ownerName ?? "Tidak terdaftar";
}

/** The confirmed plate, or what stands in for it. */
export function plateLabel(passage: Passage): string {
  if (passage.confirmedPlate) return passage.confirmedPlate;
  return passage.status === "processing" ? "Membaca…" : "Tanpa pelat";
}

/** What the gate did, or is about to do, for a passage. */
export function gateLabel(passage: Passage): string {
  if (passage.accessDecision !== "Diterima") return "Gerbang tidak dibuka";
  return (
    {
      issued: "Menunggu pengendali gerbang",
      delivered: "Menunggu giliran gerbang",
      acknowledged: "Gerbang sedang dibuka",
      executed: "Gerbang dibuka",
      failed: "Gerbang gagal dibuka",
      expired: "Perintah gerbang kedaluwarsa",
    }[passage.gateCommandStatus ?? ""] ?? "Tanpa perintah gerbang"
  );
}

export function latencyLabel(passage: Passage): string {
  if (passage.passageLatencyMs !== null) return `${passage.passageLatencyMs} ms`;
  // Only an access decision is marked displayed, so a recognition failure never has a passage latency.
  return passage.accessDecision === null ? "—" : "Belum ditampilkan";
}
