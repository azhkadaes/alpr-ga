import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";

import { cn } from "@/lib/utils";
import { confidenceTone, percent } from "@/lib/format";
import type { Decision } from "@/lib/anpr/types";

const TONE_CLASS = {
  success: "border-success-border bg-success-muted text-success",
  warning: "border-warning-border bg-warning-muted text-warning",
  danger: "border-danger-border bg-danger-muted text-danger",
} as const;

/** A passage's access decision; a recognition failure has none and needs manual handling. */
export function DecisionBadge({ decision }: { decision: Decision | null }) {
  const tone = decision === "Diterima" ? "success" : decision ? "danger" : "warning";
  const Icon = { success: CheckCircle2, danger: XCircle, warning: AlertTriangle }[tone];
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-1.5 whitespace-nowrap rounded-sm border px-2 py-0.5 text-sm font-semibold",
        TONE_CLASS[tone],
      )}
    >
      <Icon className="size-3.5" aria-hidden />
      {decision ?? "Perlu verifikasi manual"}
    </span>
  );
}

export function ConfidenceValue({ value }: { value: number }) {
  const tone = confidenceTone(value);
  return (
    <span
      className={cn(
        "tabular font-semibold",
        tone === "success" && "text-success",
        tone === "warning" && "text-warning",
        tone === "danger" && "text-danger",
      )}
    >
      {percent(value)}
    </span>
  );
}
