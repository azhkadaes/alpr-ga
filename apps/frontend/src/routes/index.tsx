import { PassageStatus } from "@/components/anpr/passage-status";
import { runtimeLabel, failureLabel } from "@/lib/anpr/monitor-labels";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Gauge,
  RefreshCw,
  ScanLine,
  ShieldX,
  XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { AppShell } from "@/components/app-shell";
import { ConfidenceBar, DecisionBadge, StatCard } from "@/components/anpr/indicators";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnpr } from "@/lib/anpr/store";
import { api } from "@/lib/anpr/api";
import { SnapshotImage } from "@/components/anpr/snapshot-image";
import { REASON_LABEL } from "@/lib/anpr/types";
import { formatDateTime, formatTime, relativeTime } from "@/lib/format";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Inference Monitor — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Pantau hasil inferensi ANPR secara real time: snapshot CCTV, confidence OCR, verifikasi whitelist, dan keputusan akses gerbang.",
      },
      { property: "og:title", content: "Inference Monitor — Gerbang OIKN" },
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
    monitorUpdatedAt,
    latestEvent,
    latestResult,
    events,
    logs,
    stats,
    health,
    failures,
    commands,
    user,
    simulateScan,
    resetDemo,
  } = useAnpr();
  const [now, setNow] = useState(() => Date.now());
  const [flash, setFlash] = useState(false);
  const [scanPending, setScanPending] = useState(false);
  const latestEventId = latestEvent?.id;

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (latestEventId === undefined) return;
    setFlash(true);
    const id = setTimeout(() => setFlash(false), 900);
    return () => clearTimeout(id);
  }, [latestEventId]);

  const isCurrentResult = currentPassage?.inferenceId === latestEventId;
  const evaluation = latestResult ? { ...latestResult.log, log: latestResult.log } : null;
  useEffect(() => {
    if (latestEventId === undefined) return;
    const frame = requestAnimationFrame(() => {
      void api.displayed(latestEventId).catch(() => {});
    });
    return () => cancelAnimationFrame(frame);
  }, [latestEventId]);

  const today = useMemo(() => {
    return {
      total: stats?.totalScans ?? 0,
      rejected: stats?.rejected ?? 0,
      avg: stats?.avgResponseMs ?? 0,
    };
  }, [stats]);

  async function handleSimulate() {
    if (scanPending) return;
    setScanPending(true);
    try {
      const log = await simulateScan();
      toast[log.decision === "Diterima" ? "success" : "error"](`${log.plate} — ${log.decision}`, {
        description: REASON_LABEL[log.reason],
      });
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Simulasi scan gagal.");
    } finally {
      setScanPending(false);
    }
  }

  return (
    <AppShell
      title="Inference Monitor"
      subtitle="Ringkasan hasil pemindaian dan kondisi sistem"
      actions={
        user.demo_mode && user.role === "admin" ? (
          <Button
            onClick={handleSimulate}
            disabled={scanPending}
            aria-busy={scanPending}
            variant="outline"
            size="sm"
            aria-label="Jalankan simulasi scan"
            className="min-h-11 gap-2 rounded-lg font-medium shadow-none hover:shadow-none"
          >
            <ScanLine className="size-4" aria-hidden />
            <span className="sm:hidden">Scan</span>
            <span className="hidden sm:inline">Simulasi Scan</span>
          </Button>
        ) : null
      }
    >
      <PassageStatus passage={currentPassage} online={online} updatedAt={monitorUpdatedAt} />
      <section className="mb-4 grid gap-4 lg:grid-cols-2" aria-label="Kondisi sistem">
        <div className="rounded-xl border bg-card p-4">
          <div className="mb-3 flex items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">Kesehatan Sistem</h2>
            <span className="text-xs text-muted-foreground">Perangkat terhubung</span>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {health.filter(
              (device) => device.kind === "inference_worker" && device.deviceId !== "demo-worker",
            ).length > 0 ? (
              health
                .filter(
                  (device) =>
                    device.kind === "inference_worker" && device.deviceId !== "demo-worker",
                )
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
                Worker belum terhubung; hasil inferensi terbaru mungkin tidak tersedia.
              </li>
            )}
          </ul>
          <p className="mt-3 border-t pt-3 text-xs text-muted-foreground">
            Perintah kontrol terakhir:{" "}
            <span className="font-medium text-foreground">
              {commands[0]?.status ?? "Belum ada"}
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
                failures.length ? "bg-warning-muted text-warning" : "bg-success-muted text-success",
              )}
            >
              {failures.length} item
            </span>
          </div>
          {failures.length ? (
            <ul className="grid gap-2">
              {failures.slice(0, 3).map((failure) => (
                <li
                  key={failure.id}
                  className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg bg-warning-muted px-3 py-2 text-sm text-warning"
                >
                  <span className="font-medium">{failureLabel(failure.failureType)}</span>
                  <span className="font-mono text-xs text-muted-foreground">
                    {formatDateTime(failure.timestamp)}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="rounded-lg bg-surface px-3 py-3 text-sm text-muted-foreground">
              Tidak ada kegagalan yang perlu ditinjau.
            </p>
          )}
        </div>
      </section>
      {!hydrated || !latestEvent || !evaluation ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
          {hydrated ? (
            <p className="rounded border p-6">Belum ada hasil inferensi. Menunggu worker.</p>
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
                  <h2 className="text-sm font-semibold">Snapshot hasil lengkap terakhir</h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">
                    {isCurrentResult
                      ? "Bukti hasil perlintasan saat ini"
                      : "Bukti hasil sebelumnya; lihat status perlintasan saat ini di atas"}
                  </p>
                </div>
                <span className="rounded-md bg-muted px-2.5 py-1 font-mono text-xs text-muted-foreground">
                  {latestEvent.cameraId}
                </span>
              </div>
              <div className="relative bg-muted">
                <SnapshotImage
                  src={latestEvent.snapshotUrl}
                  alt={`Snapshot kendaraan dengan pelat ${latestEvent.plate}`}
                  className="aspect-[16/9] w-full object-cover"
                />
                <span className="absolute bottom-2 left-2 rounded-md border bg-background/90 px-2.5 py-1.5 font-mono text-xs text-foreground shadow-sm">
                  {formatDateTime(latestEvent.timestamp)}
                </span>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-t px-4 py-3">
                <span className="text-xs text-muted-foreground">Pelat terbaca</span>
                <span className="rounded-md bg-surface px-3 py-1.5 font-mono text-sm font-semibold tracking-wider">
                  {latestEvent.plate}
                </span>
              </div>
            </section>

            {/* Result + decision */}
            <div className="flex flex-col gap-4">
              <section
                className="rounded-xl border bg-card p-4"
                aria-label="Hasil inferensi terkini"
              >
                <h2 className="text-sm font-semibold">
                  {isCurrentResult ? "Hasil perlintasan saat ini" : "Hasil lengkap sebelumnya"}
                </h2>
                <p
                  className={cn(
                    "mt-3 rounded-lg border bg-surface py-3 text-center font-mono text-2xl font-semibold tracking-[0.15em] transition-colors",
                    flash && "border-primary",
                  )}
                >
                  {latestEvent.plate}
                </p>
                <div className="mt-4 flex flex-col gap-3">
                  <ConfidenceBar label="Confidence OCR" value={latestEvent.confidenceOcr} />
                  <ConfidenceBar
                    label="Confidence Deteksi"
                    value={latestEvent.confidenceDetection}
                  />
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-2 text-sm">
                  <div className="rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">Inference ID</dt>
                    <dd className="font-mono font-medium">#{latestEvent.id}</dd>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">Latency</dt>
                    <dd className="font-mono font-medium tabular">{latestEvent.responseMs} ms</dd>
                  </div>
                  <div className="col-span-2 rounded-lg bg-surface p-2.5">
                    <dt className="text-xs text-muted-foreground">Pemilik terdaftar</dt>
                    <dd className="font-medium">{evaluation.ownerName ?? "Tidak ditemukan"}</dd>
                  </div>
                </dl>
              </section>

              <section
                className={cn(
                  "rounded-xl border p-4 text-center",
                  evaluation.decision === "Diterima"
                    ? "border-success/40 bg-success-muted"
                    : "border-danger/40 bg-danger-muted",
                )}
                aria-live="polite"
              >
                <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                  {isCurrentResult
                    ? "Keputusan perlintasan saat ini"
                    : "Keputusan hasil sebelumnya"}
                </h2>
                <p
                  className={cn(
                    "mt-2 flex items-center justify-center gap-2 text-2xl font-bold",
                    evaluation.decision === "Diterima" ? "text-success" : "text-danger",
                  )}
                >
                  {evaluation.decision === "Diterima" ? (
                    <CheckCircle2 className="size-7" aria-hidden />
                  ) : (
                    <ShieldX className="size-7" aria-hidden />
                  )}
                  Akses {evaluation.decision}
                </p>
                <p className="mt-1.5 text-sm text-foreground/80">
                  {REASON_LABEL[evaluation.reason]}
                </p>
              </section>
            </div>
          </div>

          {/* Stats */}
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Total scan hari ini"
              value={today.total}
              icon={<ScanLine className="size-4" aria-hidden />}
              tone="neutral"
            />
            <StatCard
              label="Akses ditolak"
              value={today.rejected}
              hint={
                today.total
                  ? `${Math.round((today.rejected / today.total) * 100)}% dari total`
                  : "Belum ada scan"
              }
              icon={<XCircle className="size-4" aria-hidden />}
              tone="danger"
            />
            <StatCard
              label="Rata-rata latency"
              value={`${today.avg} ms`}
              icon={<Gauge className="size-4" aria-hidden />}
              tone="success"
            />
          </div>

          {/* Recent events */}
          <section className="rounded-xl border bg-card" aria-label="Aktivitas terkini">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
              <h2 className="text-sm font-semibold">Aktivitas Terkini</h2>
              <div className="flex flex-wrap items-center gap-2">
                {user.demo_mode && user.role === "admin" && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      void resetDemo().catch(() => {});
                    }}
                    className="gap-1.5"
                  >
                    <RefreshCw className="size-3.5" aria-hidden />
                    Reset data demo
                  </Button>
                )}
                <Button variant="outline" size="sm" asChild>
                  <Link to="/logs">Lihat semua log</Link>
                </Button>
              </div>
            </div>
            <ul className="divide-y">
              {logs.slice(0, 6).map((log) => (
                <li key={log.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <Clock3 className="size-4 shrink-0 text-muted-foreground" aria-hidden />
                  <span className="font-mono text-sm font-semibold">{log.plate}</span>
                  <span className="text-sm text-muted-foreground">
                    {log.ownerName ?? "Tidak terdaftar"}
                  </span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground tabular">
                    {formatTime(log.timestamp)} · {relativeTime(log.timestamp, now)}
                  </span>
                  <DecisionBadge decision={log.decision} />
                </li>
              ))}
              {events.length === 0 && (
                <li className="px-4 py-8 text-center text-sm text-muted-foreground">
                  Belum ada aktivitas. Jalankan “Simulasi Scan” untuk memulai.
                </li>
              )}
            </ul>
          </section>
        </div>
      )}
    </AppShell>
  );
}
