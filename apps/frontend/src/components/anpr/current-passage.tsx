import type { Passage } from "@/lib/anpr/types";
import { REASON_LABEL } from "@/lib/anpr/types";
import { failureLabel, gateLabel, plateLabel } from "@/lib/anpr/monitor-labels";
import { cn } from "@/lib/utils";

/** What the box says at each stage of the current passage. */
function outcome(passage: Passage | undefined): { tone: string; title: string; detail: string } {
  if (!passage)
    return {
      tone: "text-foreground",
      title: "Belum ada perlintasan",
      detail: "Menunggu kendaraan melintasi garis pendekatan.",
    };
  if (passage.status === "processing")
    return {
      tone: "text-foreground",
      title: "Menunggu keputusan",
      detail: "Pelat sedang dibaca dari kamera.",
    };
  if (passage.accessDecision && passage.reason)
    return {
      tone: passage.accessDecision === "Diterima" ? "text-success" : "text-danger",
      title: `Akses ${passage.accessDecision}`,
      detail: passage.ownerName
        ? `${passage.ownerName} · ${REASON_LABEL[passage.reason]}`
        : REASON_LABEL[passage.reason],
    };
  return { tone: "text-warning", title: "Perlu verifikasi manual", detail: failureLabel(passage) };
}

/** The current passage over the live view: its access decision, plate and gate state. */
export function CurrentPassage({
  passage,
  online,
  className,
}: {
  passage: Passage | undefined;
  online: boolean;
  className?: string;
}) {
  const { tone, title, detail } = outcome(passage);
  return (
    <section
      aria-label="Perlintasan saat ini"
      aria-live="polite"
      className={cn("rounded-lg border bg-card p-4 shadow-md", className)}
    >
      <h2 className={cn("font-display text-3xl leading-tight", tone)}>{title}</h2>
      {passage && (
        <p className="tabular mt-1 text-3xl font-semibold leading-tight">{plateLabel(passage)}</p>
      )}
      <p className="mt-2">{detail}</p>
      {passage && passage.status !== "processing" && (
        <p className="text-muted-foreground">{gateLabel(passage)}</p>
      )}
      {passage?.source === "simulated" && (
        <p className="mt-2 text-sm font-semibold text-warning">Data simulasi</p>
      )}
      {!online && (
        <p className="mt-2 text-sm font-semibold text-danger">Data terakhir, koneksi terputus</p>
      )}
    </section>
  );
}
