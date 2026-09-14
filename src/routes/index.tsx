import { createFileRoute, Link } from "@tanstack/react-router";
import {
  CheckCircle2,
  Clock3,
  Gauge,
  RefreshCw,
  ScanLine,
  ShieldCheck,
  ShieldX,
  XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { AppShell } from "@/components/app-shell";
import {
  ConfidenceBar,
  DecisionBadge,
  OverrideBadge,
  StatCard,
} from "@/components/anpr/indicators";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnpr } from "@/lib/anpr/store";
import { evaluateInference } from "@/lib/anpr/evaluate";
import { REASON_LABEL } from "@/lib/anpr/types";
import { formatDateTime, formatTime, percent, relativeTime } from "@/lib/format";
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
  const { hydrated, latestEvent, events, logs, whitelist, simulateScan, overrideLog, resetDemo } =
    useAnpr();
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [flash, setFlash] = useState(false);

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!latestEvent) return;
    setFlash(true);
    const id = setTimeout(() => setFlash(false), 900);
    return () => clearTimeout(id);
  }, [latestEvent?.id]);

  const evaluation = useMemo(
    () => (latestEvent ? evaluateInference(latestEvent, whitelist) : null),
    [latestEvent, whitelist],
  );

  /** Log record belonging to the event on screen (carries any guard override). */
  const currentLog = useMemo(
    () => (latestEvent ? logs.find((l) => l.inferenceId === latestEvent.id) ?? null : null),
    [logs, latestEvent],
  );

  const today = useMemo(() => {
    const start = new Date();
    start.setHours(0, 0, 0, 0);
    const todays = logs.filter((l) => new Date(l.timestamp).getTime() >= start.getTime());
    const rejected = todays.filter((l) => l.decision === "Ditolak").length;
    const overrides = todays.filter((l) => l.overridden).length;
    const avg = todays.length
      ? Math.round(todays.reduce((s, l) => s + l.responseMs, 0) / todays.length)
      : 0;
    return { total: todays.length, rejected, overrides, avg };
  }, [logs]);

  function handleSimulate() {
    const log = simulateScan();
    toast[log.decision === "Diterima" ? "success" : "error"](
      `${log.plate} — ${log.decision}`,
      { description: REASON_LABEL[log.reason] },
    );
  }

  function handleOverride() {
    if (!currentLog) return;
    const updated = overrideLog(currentLog.id);
    setConfirmOpen(false);
    if (updated) {
      toast.success(`Gerbang dibuka untuk ${updated.plate}`, {
        description: "Akses sekali pakai — scan berikutnya dievaluasi ulang.",
      });
    }
  }

  const overridden = Boolean(currentLog?.overridden);
  const shownDecision = overridden ? "Diterima" : evaluation?.decision;
  const shownReason = overridden ? "GUARD_OVERRIDE" : evaluation?.reason;
  const canOverride = Boolean(currentLog) && evaluation?.decision === "Ditolak" && !overridden;

  return (
    <AppShell
      title="Inference Monitor"
      subtitle="Kamera Gerbang Utama · CAM-01"
      actions={
        <Button onClick={handleSimulate} className="min-h-11 gap-2">
          <ScanLine className="size-4" aria-hidden />
          <span className="hidden sm:inline">Simulasi Scan</span>
        </Button>
      }
    >
      {!hydrated || !latestEvent || !evaluation ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
          <Skeleton className="h-[380px] rounded-xl" />
          <Skeleton className="h-[380px] rounded-xl" />
        </div>
      ) : (
        <div className="flex flex-col gap-4">
          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
            {/* Live feed */}
            <section className="overflow-hidden rounded-xl border bg-card" aria-label="Live feed CCTV">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2.5">
                <h2 className="flex items-center gap-2 text-sm font-semibold">
                  <span className="size-2 animate-pulse rounded-full bg-danger" aria-hidden />
                  Live Feed CCTV
                </h2>
                <span className="rounded bg-muted px-2 py-0.5 font-mono text-xs text-muted-foreground">
                  {latestEvent.cameraId} · 1080p
                </span>
              </div>
              <div className="relative bg-muted">
                <img
                  src={latestEvent.snapshotUrl}
                  alt={`Snapshot kendaraan dengan pelat ${latestEvent.plate}`}
                  className="aspect-[16/9] w-full object-cover"
                />
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                  <div
                    className={cn(
                      "relative rounded-sm border-2 transition-opacity",
                      shownDecision === "Diterima" ? "border-success" : "border-danger",
                      flash && "animate-pulse",
                    )}
                    style={{ width: "42%", height: "26%", marginTop: "6%" }}
                  >
                    <span
                      className={cn(
                        "absolute -top-6 left-0 rounded px-1.5 py-0.5 font-mono text-xs font-semibold",
                        shownDecision === "Diterima"
                          ? "bg-success text-success-foreground"
                          : "bg-danger text-danger-foreground",
                      )}
                    >
                      {latestEvent.plate} · {percent(latestEvent.confidenceDetection)}
                    </span>
                  </div>
                </div>
                <span className="absolute bottom-2 left-2 rounded bg-background/80 px-2 py-1 font-mono text-xs text-foreground">
                  {formatDateTime(latestEvent.timestamp)}
                </span>
              </div>
            </section>

            {/* Result + decision */}
            <div className="flex flex-col gap-4">
              <section className="rounded-xl border bg-card p-4" aria-label="Hasil inferensi terkini">
                <h2 className="text-sm font-semibold">Hasil Inferensi Terkini</h2>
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
                  <ConfidenceBar label="Confidence Deteksi" value={latestEvent.confidenceDetection} />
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
                  shownDecision === "Diterima"
                    ? "border-success/40 bg-success-muted"
                    : "border-danger/40 bg-danger-muted",
                )}
                aria-live="polite"
              >
                <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                  Status Keputusan Akses
                </h2>
                <p
                  className={cn(
                    "mt-2 flex items-center justify-center gap-2 text-2xl font-bold",
                    shownDecision === "Diterima" ? "text-success" : "text-danger",
                  )}
                >
                  {shownDecision === "Diterima" ? (
                    <CheckCircle2 className="size-7" aria-hidden />
                  ) : (
                    <ShieldX className="size-7" aria-hidden />
                  )}
                  Akses {shownDecision}
                </p>
                <p className="mt-1.5 text-sm text-foreground/80">
                  {shownReason ? REASON_LABEL[shownReason] : ""}
                </p>

                {overridden && (
                  <div className="mt-3 flex flex-col items-center gap-1.5">
                    <OverrideBadge />
                    <p className="text-xs text-muted-foreground">
                      Alasan penolakan awal:{" "}
                      {currentLog?.originalReason ? REASON_LABEL[currentLog.originalReason] : "-"}
                    </p>
                  </div>
                )}

                {canOverride && (
                  <div className="mt-4 border-t pt-3">
                    <Button
                      onClick={() => setConfirmOpen(true)}
                      variant="outline"
                      className="min-h-11 w-full gap-2"
                    >
                      <ShieldCheck className="size-4" aria-hidden />
                      Izinkan Sekali (Override Satpam)
                    </Button>
                    <p className="mt-2 text-xs text-muted-foreground">
                      Untuk tamu yang sudah dikonfirmasi. Berlaku satu kali lewat.
                    </p>
                  </div>
                )}
              </section>
            </div>
          </div>

          {/* Stats */}
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Total scan hari ini"
              value={today.total}
              {...(today.overrides
                ? { hint: `${today.overrides} di antaranya override satpam` }
                : {})}
              icon={<ScanLine className="size-4" aria-hidden />}
              tone="neutral"
            />
            <StatCard
              label="Akses ditolak"
              value={today.rejected}
              hint={today.total ? `${Math.round((today.rejected / today.total) * 100)}% dari total` : "Belum ada scan"}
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
            <div className="flex items-center justify-between gap-3 border-b px-4 py-3">
              <h2 className="text-sm font-semibold">Aktivitas Terkini</h2>
              <div className="flex items-center gap-2">
                <Button variant="ghost" size="sm" onClick={resetDemo} className="gap-1.5">
                  <RefreshCw className="size-3.5" aria-hidden />
                  Reset data demo
                </Button>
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
                  {log.overridden && <OverrideBadge />}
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

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              Buka gerbang untuk {latestEvent?.plate ?? "kendaraan ini"}?
            </AlertDialogTitle>
            <AlertDialogDescription>
              Akses diberikan satu kali lewat dan dicatat di log sebagai “Override Satpam”. Pelat
              tidak ditambahkan ke whitelist.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className="min-h-11">Batal</AlertDialogCancel>
            <AlertDialogAction className="min-h-11" onClick={handleOverride}>
              Ya, izinkan sekali
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </AppShell>
  );
}
