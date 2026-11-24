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
  cameraId: string;
  /** The camera's inference worker; absent until it has registered. */
  worker: DeviceHealth | undefined;
}) {
  const [frameUrl, setFrameUrl] = useState<string | null>(null);
  const chosen = worker?.cameraSource ?? null;
  const reading = worker?.status === "online" ? (worker.runtime?.camera_source ?? null) : null;

  useEffect(() => {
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
      className="overflow-hidden rounded-xl border bg-card"
      aria-label="Video kamera langsung"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
        <div>
          <h2 className="text-sm font-semibold">Video kamera langsung</h2>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Garis pendekatan, kendaraan dan pelat yang dideteksi worker
          </p>
        </div>
        <span className="inline-flex flex-wrap items-center gap-2">
          {frameUrl && (
            <span className="inline-flex items-center gap-1.5 text-xs font-medium">
              <span className="size-2 rounded-full bg-destructive" aria-hidden />
              Langsung{reading && ` · ${CAMERA_SOURCE_LABEL[reading]}`}
            </span>
          )}
          {chosen && reading && chosen !== reading && (
            <span role="status" className="text-xs text-muted-foreground">
              Beralih ke {CAMERA_SOURCE_LABEL[chosen]}…
            </span>
          )}
          <span className="rounded-md bg-muted px-2.5 py-1 font-mono text-xs text-muted-foreground">
            {cameraId}
          </span>
        </span>
      </div>
      <div className="bg-muted">
        {frameUrl ? (
          <img
            src={frameUrl}
            alt={`Video langsung kamera ${cameraId} dengan anotasi deteksi`}
            className="aspect-[16/9] w-full object-contain"
          />
        ) : (
          <div
            role="status"
            className="grid aspect-[16/9] w-full place-items-center p-6 text-center text-sm text-muted-foreground"
          >
            <span className="flex flex-col items-center gap-2">
              <VideoOff className="size-6" aria-hidden />
              Video langsung tidak tersedia. Worker belum mengirim gambar kamera.
            </span>
          </div>
        )}
      </div>
    </section>
  );
}
