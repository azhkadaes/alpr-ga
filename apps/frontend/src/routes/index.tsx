import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";

import { AppShell } from "@/components/app-shell";
import { CurrentPassage } from "@/components/anpr/current-passage";
import { LiveView } from "@/components/anpr/live-view";
import { PassageDetailSheet } from "@/components/anpr/passage-detail";
import { RecentPassages } from "@/components/anpr/recent-passages";
import { Skeleton } from "@/components/ui/skeleton";
import { failureLabel } from "@/lib/anpr/monitor-labels";
import { useAnpr } from "@/lib/anpr/store";
import type { Passage } from "@/lib/anpr/types";
import { formatDateTime } from "@/lib/format";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Monitor Perlintasan — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Pantau perlintasan kendaraan secara langsung: video kamera, pelat terkonfirmasi, keputusan akses dan status gerbang.",
      },
      { property: "og:title", content: "Monitor Perlintasan — Gerbang OIKN" },
      {
        property: "og:description",
        content: "Monitor kontrol akses gerbang berbasis pengenalan pelat nomor otomatis.",
      },
    ],
  }),
  component: MonitorPage,
});

function MonitorPage() {
  const { hydrated, online, recentPassages, stats, health, recognitionFailures } = useAnpr();
  const [detail, setDetail] = useState<Passage | null>(null);

  const worker = health.find((device) => device.kind === "inference_worker");
  const cameraId = worker?.cameraId ?? recentPassages[0]?.cameraId;
  // The recent passages already show their own failures; this list keeps the ones that have scrolled off.
  const earlierFailures = recognitionFailures
    .filter((failure) => !recentPassages.some((passage) => passage.id === failure.id))
    .slice(0, 3);
  const averageLatency = stats?.averagePassageLatencyMs;
  const dailyMetrics = [
    { label: "Total perlintasan", value: stats?.passages, color: "text-foreground" },
    { label: "Akses ditolak", value: stats?.rejected, color: "text-danger" },
    { label: "Akses diterima", value: stats?.accepted, color: "text-success" },
    {
      label: "Rata-rata latensi perlintasan",
      value: averageLatency == null ? averageLatency : `${averageLatency} ms`,
      color: "text-success",
    },
  ];

  return (
    <AppShell>
      <h1 className="sr-only">Monitor Perlintasan</h1>
      {hydrated ? (
        <>
          <div className="relative grid gap-3">
            <LiveView cameraId={cameraId} worker={worker} />
            <CurrentPassage
              passage={recentPassages[0]}
              online={online}
              className="lg:absolute lg:left-4 lg:top-4 lg:max-w-sm"
            />
          </div>

          <section aria-labelledby="daily-summary" className="mt-6">
            <h2
              id="daily-summary"
              className="mb-3 font-display text-2xl font-semibold tracking-tight"
            >
              Ringkasan hari ini
            </h2>
            <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {dailyMetrics.map(({ label, value, color }) => (
                <div
                  key={label}
                  className="flex flex-col justify-between gap-2 rounded-lg border bg-card p-3 sm:p-4"
                >
                  <dt className="text-sm font-medium text-muted-foreground">{label}</dt>
                  {value == null ? (
                    <dd className="text-sm text-muted-foreground">
                      {value === null ? "Belum ada" : "Tidak tersedia"}
                    </dd>
                  ) : (
                    <dd className={`tabular text-2xl font-semibold ${color}`}>{value}</dd>
                  )}
                </div>
              ))}
            </dl>
          </section>

          <section aria-label="Perlintasan terbaru" className="mt-6">
            <h2 className="mb-3 font-display text-2xl font-semibold tracking-tight">
              Perlintasan terbaru
            </h2>
            {recentPassages.length ? (
              <RecentPassages passages={recentPassages} onOpen={setDetail} />
            ) : (
              <p className="text-muted-foreground">
                Kendaraan yang melintasi garis pendekatan akan muncul di sini.
              </p>
            )}
          </section>

          {earlierFailures.length > 0 && (
            <section aria-label="Verifikasi manual sebelumnya" className="mt-6">
              <h2 className="mb-2 font-semibold">Verifikasi manual sebelumnya</h2>
              <ul className="border-t">
                {earlierFailures.map((failure) => (
                  <li key={failure.id} className="border-b">
                    <button
                      type="button"
                      onClick={() => setDetail(failure)}
                      aria-haspopup="dialog"
                      className="flex min-h-11 w-full cursor-pointer flex-wrap items-center justify-between gap-x-4 px-2 py-2 text-left text-sm hover:bg-muted"
                    >
                      <span>{failureLabel(failure)}</span>
                      <span className="tabular text-muted-foreground">
                        {formatDateTime(failure.crossedAt)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      ) : (
        <Skeleton className="aspect-video max-h-[60dvh] w-full rounded-lg" />
      )}
      <PassageDetailSheet passage={detail} onClose={() => setDetail(null)} />
    </AppShell>
  );
}
