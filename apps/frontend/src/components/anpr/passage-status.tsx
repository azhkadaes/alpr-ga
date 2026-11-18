import type { CurrentPassage } from "@/lib/anpr/api";
import { failureLabel, passageLabel } from "@/lib/anpr/monitor-labels";
import { formatDateTime } from "@/lib/format";
import { SnapshotImage } from "./snapshot-image";

export function PassageStatus({
  passage,
  online,
  updatedAt,
}: {
  passage: CurrentPassage | null;
  online: boolean;
  updatedAt: string | null;
}) {
  const needsReview = passage?.status === "failed" || passage?.status === "timed_out";
  return (
    <section className="mb-4 rounded-xl border bg-card p-4" aria-label="Perlintasan saat ini">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold">Perlintasan saat ini</h2>
          <p role="status" className="mt-2 font-medium">
            {passage ? passageLabel(passage.status) : "Belum ada perlintasan yang diproses"}
            {!online && " · Data terakhir, koneksi terputus"}
          </p>
          {passage && (
            <p className="mt-1 text-xs text-muted-foreground">
              #{passage.id} · {passage.cameraId} · {formatDateTime(passage.startedAt)}
            </p>
          )}
        </div>
        {passage?.source === "simulated" && (
          <span className="rounded-md bg-warning-muted px-2 py-1 text-xs text-warning">
            Data simulasi
          </span>
        )}
      </div>
      {passage && (
        <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm">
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
            <dd>
              {(
                {
                  issued: "Menunggu pengendali",
                  delivered: "Diterima pengendali",
                  acknowledged: "Dikonfirmasi",
                  executed: "Dilaksanakan",
                  failed: "Gagal",
                  expired: "Kedaluwarsa",
                } as Record<string, string>
              )[passage.commandStatus ?? ""] ?? "Belum ada perintah"}
            </dd>
          </div>
        </dl>
      )}
      {needsReview && (
        <div className="mt-3 rounded-lg bg-warning-muted p-3 text-sm text-warning">
          <p>
            {failureLabel(passage.failureType, passage.ocrStatus)} Keputusan akses otomatis belum
            tersedia untuk perlintasan ini.
          </p>
          {passage.snapshotUrl && (
            <SnapshotImage
              src={passage.snapshotUrl}
              alt="Bukti perlintasan yang memerlukan verifikasi"
              className="mt-3 max-h-56 w-full rounded-md object-contain"
            />
          )}
        </div>
      )}
      {updatedAt && (
        <p className="mt-3 text-xs text-muted-foreground">
          Status terakhir diperbarui {formatDateTime(updatedAt)}
        </p>
      )}
    </section>
  );
}
