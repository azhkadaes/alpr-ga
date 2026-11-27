import { AlertTriangle, CheckCircle2, ScanLine, ShieldX, type LucideIcon } from "lucide-react";

import type { Passage } from "@/lib/anpr/types";
import { REASON_LABEL } from "@/lib/anpr/types";
import { failureLabel, passageLabel } from "@/lib/anpr/monitor-labels";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ConfidenceBar } from "./indicators";
import { SnapshotImage } from "./snapshot-image";

type Tone = "neutral" | "success" | "danger" | "warning";

/** What the decision box says at each stage of the current passage, and the stage's tone. */
function outcome(passage: Passage | null): {
  tone: Tone;
  title: string;
  detail: string;
  Icon: LucideIcon;
} {
  if (!passage)
    return {
      tone: "neutral",
      title: "Belum ada perlintasan",
      detail: "Menunggu kendaraan melintasi garis pendekatan.",
      Icon: ScanLine,
    };
  if (passage.status === "processing")
    return {
      tone: "neutral",
      title: "Menunggu keputusan",
      detail: "Pelat sedang dibaca dari kamera.",
      Icon: ScanLine,
    };
  if (passage.status === "decided" && passage.accessDecision && passage.reason) {
    const accepted = passage.accessDecision === "Diterima";
    return {
      tone: accepted ? "success" : "danger",
      title: `Akses ${passage.accessDecision}`,
      detail: REASON_LABEL[passage.reason],
      Icon: accepted ? CheckCircle2 : ShieldX,
    };
  }
  return {
    tone: "warning",
    title: "Perlu verifikasi manual",
    detail: "Keputusan akses otomatis belum tersedia.",
    Icon: AlertTriangle,
  };
}

const BOX: Record<Tone, string> = {
  neutral: "border-primary/40 bg-surface text-primary",
  success: "border-success/40 bg-success-muted text-success",
  danger: "border-danger/40 bg-danger-muted text-danger",
  warning: "border-warning/40 bg-warning-muted text-warning",
};

const GATE_LABEL: Record<string, string> = {
  issued: "Menunggu pengendali",
  delivered: "Diterima pengendali",
  acknowledged: "Dikonfirmasi",
  executed: "Dilaksanakan",
  failed: "Gagal",
  expired: "Kedaluwarsa",
};

/** The current passage beside the live view: its plate and details, then its access decision at every stage. */
export function PassageStatus({
  passage,
  online,
  updatedAt,
  flash = false,
}: {
  passage: Passage | null;
  online: boolean;
  updatedAt: string | null;
  flash?: boolean;
}) {
  const needsReview = passage?.status === "failed" || passage?.status === "expired";
  const { tone, title, detail, Icon } = outcome(passage);
  return (
    <div className="flex flex-col gap-3">
      <section className="rounded-xl border bg-card p-3" aria-label="Perlintasan saat ini">
        <div className="flex items-baseline justify-between gap-2">
          <h2 className="text-sm font-semibold">Perlintasan saat ini</h2>
          {passage?.source === "simulated" && (
            <span className="rounded-md bg-warning-muted px-2 py-0.5 text-xs text-warning">
              Data simulasi
            </span>
          )}
        </div>
        <p role="status" className="mt-0.5 text-xs text-muted-foreground">
          {passage
            ? `${passageLabel(passage.status)} · #${passage.id} · ${formatDateTime(passage.crossedAt)}`
            : "Belum ada perlintasan yang diproses"}
          {!online && " · Data terakhir, koneksi terputus"}
        </p>
        <p
          className={cn(
            "mt-2 rounded-lg border bg-surface py-2 text-center font-mono text-2xl font-semibold tracking-[0.15em] transition-colors",
            flash && "border-primary",
          )}
        >
          {passage?.confirmedPlate ??
            (passage?.status === "processing" ? "Membaca…" : passage ? "Tanpa pelat" : "—")}
        </p>
        {passage?.confidenceOcr != null && passage.confidenceDetection != null && (
          <div className="mt-2 grid grid-cols-2 gap-3">
            <ConfidenceBar label="OCR" value={passage.confidenceOcr} />
            <ConfidenceBar label="Deteksi" value={passage.confidenceDetection} />
          </div>
        )}
        {passage && (
          <dl className="mt-2 grid grid-cols-2 gap-x-3 gap-y-1.5 text-sm">
            <div>
              <dt className="text-xs text-muted-foreground">Pembacaan cocok</dt>
              <dd>
                {passage.source === "simulated"
                  ? "Simulasi"
                  : passage.confirmationCount === null
                    ? "Belum tercatat"
                    : `${passage.confirmationCount} frame`}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Eksekusi gerbang</dt>
              <dd>{GATE_LABEL[passage.gateCommandStatus ?? ""] ?? "Belum ada perintah"}</dd>
            </div>
            {passage.status === "decided" && (
              <>
                <div>
                  <dt className="text-xs text-muted-foreground">Pemilik terdaftar</dt>
                  <dd className="truncate font-medium" title={passage.ownerName ?? undefined}>
                    {passage.ownerName ?? "Tidak ditemukan"}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Latensi perlintasan</dt>
                  <dd className="font-mono tabular">
                    {passage.passageLatencyMs === null
                      ? "Mengukur..."
                      : `${passage.passageLatencyMs} ms`}
                  </dd>
                </div>
              </>
            )}
          </dl>
        )}
        {needsReview && (
          <div className="mt-2 rounded-lg bg-warning-muted p-2.5 text-sm text-warning">
            <p>
              {failureLabel(passage)} Keputusan akses otomatis belum tersedia untuk perlintasan ini.
            </p>
            {passage.snapshotUrl && (
              <SnapshotImage
                src={passage.snapshotUrl}
                alt="Bukti perlintasan yang memerlukan verifikasi"
                className="mt-2 max-h-40 w-full rounded-md object-contain"
              />
            )}
          </div>
        )}
        {updatedAt && (
          <p className="mt-2 text-xs text-muted-foreground">
            Diperbarui {formatDateTime(updatedAt)}
          </p>
        )}
      </section>
      <section
        className={cn("rounded-xl border px-3 py-2.5 text-center", BOX[tone])}
        aria-live="polite"
      >
        <h2 className="text-xs font-semibold uppercase tracking-widest text-muted-foreground">
          Keputusan akses perlintasan saat ini
        </h2>
        <p className="mt-1 flex items-center justify-center gap-2 text-xl font-bold">
          <Icon className="size-6 shrink-0" aria-hidden />
          {title}
        </p>
        <p className="mt-0.5 text-sm text-foreground/80">{detail}</p>
      </section>
    </div>
  );
}
