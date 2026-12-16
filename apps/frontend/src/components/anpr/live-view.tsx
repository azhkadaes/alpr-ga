import { useEffect, useState } from "react";
import { VideoOff } from "lucide-react";

import { api, type CameraSource, type DeviceHealth } from "@/lib/anpr/api";

// The worker sends at most five frames a second, so polling faster would only repeat frames.
const POLL_MS = 200;

const CAMERA_SOURCE_LABEL: Record<CameraSource, string> = {
  clip: "Klip video",
  nvr: "NVR",
  webcam: "Webcam",
};

/** The camera as the worker sees it: its latest frame with the approach line and detections drawn on it. */
export function LiveView({
  cameraId,
  worker,
}: {
  /** Unknown until a worker or a passage names the camera. */
  cameraId: string | undefined;
  /** The camera's inference worker; absent until it has registered. */
  worker: DeviceHealth | undefined;
}) {
  const [frameUrl, setFrameUrl] = useState<string | null>(null);
  const chosen = worker?.cameraSource ?? null;
  const reading = worker?.status === "online" ? (worker.runtime?.camera_source ?? null) : null;

  useEffect(() => {
    if (!cameraId) return;
    let cancelled = false;
    let current: string | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();

    const show = (url: string | null) => {
      if (current) URL.revokeObjectURL(current);
      current = url;
      setFrameUrl(url);
    };

    const poll = async () => {
      // A hidden tab has nobody watching, so it stops fetching frames until it is shown again.
      if (document.visibilityState === "visible") {
        try {
          const blob = await api.liveFrame(cameraId, controller.signal);
          if (cancelled) return;
          show(blob ? URL.createObjectURL(blob) : null);
        } catch {
          if (cancelled) return;
          show(null);
        }
      }
      timer = setTimeout(() => void poll(), POLL_MS);
    };
    void poll();

    return () => {
      cancelled = true;
      controller.abort();
      clearTimeout(timer);
      if (current) URL.revokeObjectURL(current);
    };
  }, [cameraId]);

  return (
    <section
      aria-label="Video kamera langsung"
      className="relative aspect-video w-full overflow-hidden rounded-lg bg-video text-white lg:aspect-auto lg:h-[clamp(20rem,calc(100dvh-23rem),56rem)]"
    >
      {frameUrl ? (
        <img
          src={frameUrl}
          alt={`Video langsung kamera ${cameraId} dengan anotasi deteksi`}
          className="size-full object-contain"
        />
      ) : (
        <div
          role="status"
          className="flex size-full flex-col items-center justify-center gap-2 p-6 text-center text-sm text-white/80"
        >
          <VideoOff className="size-6" aria-hidden />
          <p>Video langsung tidak tersedia. Worker belum mengirim gambar kamera.</p>
        </div>
      )}
      <div className="absolute right-3 top-3 flex flex-wrap justify-end gap-2 text-sm font-semibold">
        {chosen && reading && chosen !== reading && (
          <span role="status" className="rounded-md bg-black/75 px-2.5 py-1">
            Beralih ke {CAMERA_SOURCE_LABEL[chosen]}…
          </span>
        )}
        {frameUrl && (
          <span className="inline-flex items-center gap-2 rounded-md bg-black/75 px-2.5 py-1">
            <span className="size-2 rounded-full bg-[#ff7362]" aria-hidden />
            Langsung{reading && ` · ${CAMERA_SOURCE_LABEL[reading]}`} · {cameraId}
          </span>
        )}
      </div>
    </section>
  );
}
