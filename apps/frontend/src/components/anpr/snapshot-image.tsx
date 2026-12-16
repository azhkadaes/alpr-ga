import { useState, type ImgHTMLAttributes } from "react";
import { snapshotUrl } from "@/lib/anpr/api";

export function SnapshotImage({ src, ...props }: ImgHTMLAttributes<HTMLImageElement>) {
  const [failed, setFailed] = useState<string | null>(null);
  if (!src || failed === src)
    return (
      <div
        role="status"
        className="grid min-h-32 place-items-center rounded-md bg-muted p-6 text-center text-sm text-muted-foreground"
      >
        <p>Snapshot belum dapat ditampilkan atau sudah kedaluwarsa.</p>
        {src && (
          <button
            type="button"
            className="mt-2 min-h-11 underline underline-offset-4"
            onClick={() => setFailed(null)}
          >
            Coba lagi
          </button>
        )}
      </div>
    );
  return <img {...props} src={snapshotUrl(src)} onError={() => setFailed(src ?? null)} />;
}
