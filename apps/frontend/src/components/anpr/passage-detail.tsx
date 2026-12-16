import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { api } from "@/lib/anpr/api";
import { failureLabel, gateLabel, latencyLabel, plateLabel } from "@/lib/anpr/monitor-labels";
import { REASON_LABEL, type Passage } from "@/lib/anpr/types";
import { formatDateTime, percent } from "@/lib/format";
import { ConfidenceValue, DecisionBadge } from "./indicators";
import { SnapshotImage } from "./snapshot-image";

/** One passage in full. The row it was opened from shows at once, then the current record replaces it. */
export function PassageDetail({ passage: opened }: { passage: Passage }) {
  const [passage, setPassage] = useState(opened);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    setError("");
    api
      .passage(opened.id)
      .then((result) => {
        if (active) setPassage(result);
      })
      .catch((e) => {
        if (active) setError(e instanceof Error ? e.message : "Server tidak menjawab.");
      });
    return () => {
      active = false;
    };
  }, [opened.id, attempt]);

  const details: [string, React.ReactNode][] = [
    ["Waktu", formatDateTime(passage.crossedAt)],
    ["Pemilik", passage.ownerName ?? (passage.accessDecision ? "Tidak terdaftar" : "—")],
    ["Gerbang", gateLabel(passage)],
    [
      "Confidence OCR",
      passage.confidenceOcr === null ? "—" : <ConfidenceValue value={passage.confidenceOcr} />,
    ],
    [
      "Confidence deteksi",
      passage.confidenceDetection === null ? "—" : percent(passage.confidenceDetection),
    ],
    [
      "Pembacaan cocok",
      passage.confirmationCount === null ? "—" : `${passage.confirmationCount} frame`,
    ],
    ["Latensi perlintasan", latencyLabel(passage)],
    ["Kamera", passage.cameraId],
    ["ID perlintasan", `#${passage.id}`],
  ];

  return (
    <div className="grid gap-4">
      <SnapshotImage
        src={passage.snapshotUrl ?? ""}
        alt={`Snapshot perlintasan #${passage.id}`}
        className="aspect-video w-full rounded-md bg-video object-contain"
      />
      <div className="grid gap-2">
        <h2 className="tabular text-2xl font-semibold leading-tight">{plateLabel(passage)}</h2>
        {passage.status !== "processing" && <DecisionBadge decision={passage.accessDecision} />}
        <p>
          {passage.status === "processing"
            ? "Pelat sedang dibaca dari kamera."
            : passage.reason
              ? REASON_LABEL[passage.reason]
              : `${failureLabel(passage)} Periksa snapshot dan tangani perlintasan ini secara manual.`}
        </p>
        {passage.source === "simulated" && (
          <p className="text-sm font-semibold text-warning">Data simulasi</p>
        )}
      </div>
      {error && (
        <div
          role="alert"
          className="grid gap-2 rounded-md border border-danger-border bg-danger-muted p-3 text-sm text-danger"
        >
          <p>Detail terbaru gagal dimuat: {error}</p>
          <Button
            variant="outline"
            className="w-fit text-foreground"
            onClick={() => setAttempt((n) => n + 1)}
          >
            Coba lagi
          </Button>
        </div>
      )}
      <dl className="text-sm">
        {details.map(([term, value]) => (
          <div key={term} className="flex justify-between gap-4 border-t py-2">
            <dt className="shrink-0 text-muted-foreground">{term}</dt>
            <dd className="tabular text-right">{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function PassageDetailSheet({
  passage,
  onClose,
}: {
  passage: Passage | null;
  onClose: () => void;
}) {
  return (
    <Sheet open={passage !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-md" aria-describedby={undefined}>
        <SheetTitle className="mb-4 pr-8 font-display font-normal">Detail perlintasan</SheetTitle>
        {passage && <PassageDetail key={passage.id} passage={passage} />}
      </SheetContent>
    </Sheet>
  );
}
