import { useEffect, useRef } from "react";

import { api } from "@/lib/anpr/api";
import { gateLabel, ownerOrFailureLabel, plateLabel } from "@/lib/anpr/monitor-labels";
import type { Passage } from "@/lib/anpr/types";
import { formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { DecisionBadge } from "./indicators";

/** The newest passages, newest first, each with its own access decision and gate state. */
export function RecentPassages({
  passages,
  onOpen,
}: {
  passages: Passage[];
  onOpen: (passage: Passage) => void;
}) {
  const reported = useRef(new Set<number>());
  useEffect(() => {
    const undisplayed = passages.filter(
      (p) => p.accessDecision !== null && p.passageLatencyMs === null,
    );
    if (!undisplayed.length) return;
    // Passage latency ends when the access decision is on screen (ADR 0001), so report it after the next paint.
    const frame = requestAnimationFrame(() => {
      for (const { id } of undisplayed) {
        if (reported.current.has(id)) continue;
        reported.current.add(id);
        // Keep in-flight and successful reports deduplicated; a failed report retries on the next poll.
        void api.markPassageDisplayed(id).catch(() => reported.current.delete(id));
      }
    });
    return () => cancelAnimationFrame(frame);
  }, [passages]);

  return (
    <ol className="grid gap-3 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
      {passages.map((passage, index) => (
        <li key={passage.id}>
          <button
            type="button"
            onClick={() => onOpen(passage)}
            aria-haspopup="dialog"
            className={cn(
              "flex h-full w-full cursor-pointer flex-col items-start rounded-lg border bg-card p-4 text-left transition-colors hover:bg-muted",
              index === 0 && "border-brand ring-1 ring-brand",
            )}
          >
            <span className="tabular flex w-full justify-between gap-2 text-sm text-muted-foreground">
              {formatTime(passage.crossedAt)}
              {index === 0 && <span className="font-semibold text-foreground">Saat ini</span>}
            </span>
            <span className="tabular mb-2 mt-1 text-xl font-semibold">{plateLabel(passage)}</span>
            {passage.status === "processing" ? (
              <span className="text-sm text-muted-foreground">Menunggu keputusan</span>
            ) : (
              <>
                <DecisionBadge decision={passage.accessDecision} />
                <span className="mt-2 text-sm">{ownerOrFailureLabel(passage)}</span>
                <span className="text-sm text-muted-foreground">{gateLabel(passage)}</span>
              </>
            )}
          </button>
        </li>
      ))}
    </ol>
  );
}
