import { PassageStatus } from "@/components/anpr/passage-status";
import { failureLabel, ownerOrFailureLabel, runtimeLabel } from "@/lib/anpr/monitor-labels";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Gauge,
  ScanLine,
  ShieldX,
  XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { ConfidenceBar, DecisionBadge, StatCard } from "@/components/anpr/indicators";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnpr } from "@/lib/anpr/store";
import { api } from "@/lib/anpr/api";
import { LiveView } from "@/components/anpr/live-view";
import { SnapshotImage } from "@/components/anpr/snapshot-image";
import { REASON_LABEL } from "@/lib/anpr/types";
import { formatDateTime, formatTime, relativeTime } from "@/lib/format";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Monitor Perlintasan — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Pantau perlintasan kendaraan secara real time: snapshot CCTV, pelat terkonfirmasi, confidence OCR, dan keputusan akses gerbang.",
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
  const {
    hydrated,
    online,
    currentPassage,
    lastDecidedPassage: decided,
    monitorUpdatedAt,
    accessLog,
    stats,
    health,
    recognitionFailures,
    gateCommands,
  } = useAnpr();
  const [now, setNow] = useState(() => Date.now());
  const [flash, setFlash] = useState(false);
  const decidedId = decided?.id;

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (decidedId === undefined) return;
    setFlash(true);
    const id = setTimeout(() => setFlash(false), 900);
    return () => clearTimeout(id);
  }, [decidedId]);

  const isCurrentPassage = currentPassage?.id === decidedId;
  const liveCameraId = health.find((device) => device.kind === "inference_worker")?.cameraId;
  useEffect(() => {
    if (decidedId === undefined) return;
    // Passage latency ends when the access decision is on screen (ADR 0001), so report it after the next paint.
    const frame = requestAnimationFrame(() => {
      void api.markPassageDisplayed(decidedId).catch(() => {});
    });
    return () => cancelAnimationFrame(frame);
  }, [decidedId]);

  const today = useMemo(() => {
    return {
      passages: stats?.passages ?? 0,
      rejected: stats?.rejected ?? 0,
      averageLatency: stats?.averagePassageLatencyMs ?? null,
    };
  }, [stats]);

  return (
    <AppShell
      title="Monitor Perlintasan"
      subtitle="Perlintasan terkini, keputusan akses dan kondisi sistem"
    >
      <PassageStatus passage={currentPassage} online={online} updatedAt={monitorUpdatedAt} />
      <section className="mb-4 grid gap-4 lg:grid-cols-2" aria-label="Kondisi sistem">
        <div className="rounded-xl border bg-card p-4">
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">Kesehatan Sistem</h2>
            <span className="text-xs text-muted-foreground">Perangkat terhubung</span>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {health.some((device) => device.kind === "inference_worker") ? (
              health
                .filter((device) => device.kind === "inference_worker")
                .map((device) => (
                  <li
                    key={device.deviceId}
                    className="flex min-w-0 flex-wrap items-center justify-between gap-3 rounded-lg bg-surface px-3 py-2.5"
                  >
                    <span className="min-w-0 truncate text-sm">
                      Worker{" "}
                      <span className="font-mono text-xs text-muted-foreground">
                        {device.deviceId}
                      </span>
                    </span>
                    <span className="inline-flex items-center gap-1.5 text-xs font-medium">
                      <span
                        className={cn(
                          "size-2 rounded-full",
                          device.status === "online" && device.runtime?.state === "ready"
                            ? "bg-success"
                            : "bg-warning",
                        )}
                        aria-hidden
                      />
                      {runtimeLabel(device)}
                    </span>
                  </li>
                ))
            ) : (
              <li
                className="flex items-center gap-2 rounded-lg bg-warning-muted px-3 py-2.5 text-sm text-warning sm:col-span-2"
                role="status"
              >
                <AlertTriangle className="size-4 shrink-0" aria-hidden />
                Worker belum terhubung; perlintasan terbaru mungkin tidak tersedia.
              </li>
            )}
          </ul>
          <p className="mt-3 border-t pt-3 text-xs text-muted-foreground">
            Perintah gerbang terakhir:{" "}
            <span className="font-medium text-foreground">
              {gateCommands[0]?.status ?? "Belum ada"}
            </span>
            . Keputusan akses ditampilkan terpisah dari status eksekusi gerbang.
          </p>
        </div>
        <div className="rounded-xl border bg-card p-4">
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">Perlu Verifikasi Manual</h2>
            <span
              className={cn(
                "rounded-full px-2.5 py-1 text-xs font-semibold",
                recognitionFailures.length
                  ? "bg-warning-muted text-warning"
                  : "bg-success-muted text-success",
              )}
            >
              {recognitionFailures.length} item
            </span>
          </div>
          {recognitionFailures.length ? (
            <ul className="grid gap-2">
              {recognitionFailures.slice(0, 3).map((failure) => (
                <li
                  key={failure.id}
                  className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg bg-warning-muted px-3 py-2 text-sm text-warning"
                >
                  <span className="font-medium">{failureLabel(failure)}</span>
                  <span className="font-mono text-xs text-muted-foreground">
                    {formatDateTime(failure.crossedAt)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-lg bg-surface px-3 py-3 text-sm text-muted-foreground">
              Tidak ada kegagalan pengenalan yang perlu ditinjau.
            </p>
          )}
        </div>
      </section>
      {liveCameraId && <LiveView cameraId={liveCameraId} />}
      {!hydrated || !decided ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
          {hydrated ? (
            <p className="rounded border p-6">Belum ada keputusan akses. Menunggu worker.</p>
          ) : (
            <Skeleton className="h-[380px] rounded-xl" />
          )}
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
            {/* Snapshot only: detector coordinates and a live stream are not provided here. */}
            <section
              className="overflow-hidden rounded-xl border bg-card"
              aria-label="Snapshot kamera terbaru"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
                <div>
                  <h2 className="text-sm font-semibold">Snapshot keputusan akses terakhir</h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {isCurrentPassage
                      ? "Bukti hasil perlintasan saat ini"
                      : "Bukti hasil sebelumnya; lihat status perlintasan saat ini di atas"}
                  </p>
                </div>
                <span className="rounded-md bg-muted px-2.5 py-1 font-mono text-xs text-muted-foreground">
                  {decided.cameraId}
                </span>
              </div>
              <div className="relative bg-muted">
                <SnapshotImage
                  src={decided.snapshotUrl ?? ""}
                  alt={`Snapshot kendaraan dengan pelat ${decided.confirmedPlate}`}
                  className="aspect-[16/9] w-full object-cover"
                />
                <span className="absolute bottom-2 left-2 rounded-md border bg-background/90 px-2.5 py-1.5 font-mono text-xs text-foreground shadow-sm">
                  {formatDateTime(decided.crossedAt)}
                </span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-3">
                <span className="text-xs text-muted-foreground">Pelat terkonfirmasi</span>
                <span className="rounded-md bg-surface px-3 py-1.5 font-mono text-sm font-semibold tracking-wider">
                  {decided.confirmedPlate}
                </span>
              </div>
            </section>

            {/* Confirmed plate + access decision */}
            <div className="flex flex-col gap-4">
              <section className="rounded-xl border bg-card p-4" aria-label="Pelat terkonfirmasi">
                <h2 className="text-sm font-semibold">
                  {isCurrentPassage ? "Pelat perlintasan saat ini" : "Pelat perlintasan sebelumnya"}
                </h2>
                <p
                  className={cn(
                    "mt-3 rounded-lg border bg-surface py-3 text-center font-mono text-2xl font-semibold tracking-[0.15em] transition-colors",
                    flash && "border-primary",
                  )}
                >
                  {decided.confirmedPlate}
                </p>
                <div className="mt-4 flex flex-col gap-3">
                  <ConfidenceBar label="Confidence OCR" value={decided.confidenceOcr} />
                  <ConfidenceBar label="Confidence Deteksi" value={decided.confidenceDetection} />
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-2 text-sm">
                  <div className="rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">ID Perlintasan</dt>
                    <dd className="font-mono font-medium">#{decided.id}</dd>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">Latensi perlintasan</dt>
                    <dd className="font-mono font-medium tabular">
                      {decided.passageLatencyMs === null
                        ? "Mengukur..."
                        : `${decided.passageLatencyMs} ms`}
                    </dd>
                  </div>
                  <div className="col-span-2 rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">Pemilik terdaftar</dt>
                    <dd className="font-medium">{decided.ownerName ?? "Tidak ditemukan"}</dd>
                  </div>
                </dl>
              </section>

              <section
                className={cn(
                  "rounded-xl border p-4 text-center",
                  decided.accessDecision === "Diterima"
                    ? "border-success/40 bg-success-muted"
                    : "border-danger/40 bg-danger-muted",
                )}
                aria-live="polite"
              >
                <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                  {isCurrentPassage
                    ? "Keputusan akses perlintasan saat ini"
                    : "Keputusan akses perlintasan sebelumnya"}
                </h2>
                <p
                  className={cn(
                    "mt-2 flex items-center justify-center gap-2 text-2xl font-bold",
                    decided.accessDecision === "Diterima" ? "text-success" : "text-danger",
                  )}
                >
                  {decided.accessDecision === "Diterima" ? (
                    <CheckCircle2 className="size-7" aria-hidden />
                  ) : (
                    <ShieldX className="size-7" aria-hidden />
                  )}
                  Akses {decided.accessDecision}
                </p>
                <p className="mt-1.5 text-sm text-foreground/80">{REASON_LABEL[decided.reason]}</p>
              </section>
            </div>
          </div>

          {/* Stats */}
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Perlintasan hari ini"
              value={today.passages}
              icon={<ScanLine className="size-4" aria-hidden />}
              tone="neutral"
            />
            <StatCard
              label="Akses ditolak"
              value={today.rejected}
              hint={
                today.passages
                  ? `${Math.round((today.rejected / today.passages) * 100)}% dari perlintasan`
                  : "Belum ada perlintasan"
              }
              icon={<XCircle className="size-4" aria-hidden />}
              tone="danger"
            />
            <StatCard
              label="Rata-rata latensi perlintasan"
              value={today.averageLatency === null ? "Belum ada" : `${today.averageLatency} ms`}
              icon={<Gauge className="size-4" aria-hidden />}
              tone="success"
            />
          </div>

          {/* Recent access log entries */}
          <section className="rounded-xl border bg-card" aria-label="Aktivitas terkini">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
              <h2 className="text-sm font-semibold">Aktivitas Terkini</h2>
              <Button variant="outline" size="sm" asChild>
                <Link to="/access-log">Lihat log akses</Link>
              </Button>
            </div>
            <ul className="divide-y">
              {accessLog.slice(0, 6).map((passage) => (
                <li key={passage.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <Clock3 className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span className="font-mono text-sm font-semibold">
                    {passage.confirmedPlate ?? "Tanpa pelat"}
                  </span>
                  <span className="text-sm text-muted-foreground">
                    {ownerOrFailureLabel(passage)}
                  </span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground tabular">
                    {formatTime(passage.crossedAt)} · {relativeTime(passage.crossedAt, now)}
                  </span>
                  <DecisionBadge decision={passage.accessDecision} />
                </li>
              ))}
              {accessLog.length === 0 && (
                <li className="px-4 py-8 text-center text-sm text-muted-foreground">
                  Belum ada aktivitas. Menunggu worker.
                </li>
              )}
            </ul>
          </section>
        </div>
      )}
    </AppShell>
  );
}
