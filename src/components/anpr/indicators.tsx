import { CheckCircle2, MinusCircle, ShieldCheck, XCircle } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";
import { confidenceTone, percent } from "@/lib/format";
import type { Decision } from "@/lib/anpr/types";

const TONE_CLASS = {
  success: "bg-success-muted text-success",
  warning: "bg-warning-muted text-warning",
  danger: "bg-danger-muted text-danger",
  neutral: "bg-muted text-muted-foreground",
} as const;

export function DecisionBadge({ decision, className }: { decision: Decision; className?: string }) {
  const accepted = decision === "Diterima";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold",
        accepted ? TONE_CLASS.success : TONE_CLASS.danger,
        className,
      )}
    >
      {accepted ? (
        <CheckCircle2 className="size-3.5" aria-hidden />
      ) : (
        <XCircle className="size-3.5" aria-hidden />
      )}
      {decision}
    </span>
  );
}

export function OverrideBadge({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold",
        TONE_CLASS.warning,
        className,
      )}
      title="Akses diberikan manual oleh satpam"
    >
      <ShieldCheck className="size-3.5" aria-hidden />
      Override Satpam
    </span>
  );
}

export function WhitelistBadge({ verified }: { verified: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 text-sm",
        verified ? "text-success" : "text-muted-foreground",
      )}
    >
      {verified ? (
        <CheckCircle2 className="size-3.5" aria-hidden />
      ) : (
        <MinusCircle className="size-3.5" aria-hidden />
      )}
      {verified ? "Terdaftar" : "Tidak ada"}
    </span>
  );
}

export function ConfidenceValue({ value }: { value: number }) {
  const tone = confidenceTone(value);
  return (
    <span
      className={cn(
        "font-mono text-sm font-medium tabular",
        tone === "success" && "text-success",
        tone === "warning" && "text-warning",
        tone === "danger" && "text-danger",
      )}
    >
      {percent(value)}
    </span>
  );
}

export function ConfidenceBar({ label, value }: { label: string; value: number }) {
  const tone = confidenceTone(value);
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <span className="text-sm text-muted-foreground">{label}</span>
        <ConfidenceValue value={value} />
      </div>
      <div
        className="h-2 overflow-hidden rounded-full bg-muted"
        role="progressbar"
        aria-label={label}
        aria-valuenow={Math.round(value * 100)}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className={cn(
            "h-full rounded-full transition-[width] duration-500",
            tone === "success" && "bg-success",
            tone === "warning" && "bg-warning",
            tone === "danger" && "bg-danger",
          )}
          style={{ width: `${Math.round(value * 100)}%` }}
        />
      </div>
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  icon?: ReactNode;
  tone?: keyof typeof TONE_CLASS;
}) {
  return (
    <div className="rounded-xl border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground">{label}</p>
          <p className="mt-1 font-mono text-2xl font-semibold tabular">{value}</p>
          {hint && <p className="mt-1 text-xs text-muted-foreground">{hint}</p>}
        </div>
        {icon && (
          <span className={cn("flex size-9 items-center justify-center rounded-lg", TONE_CLASS[tone])}>
            {icon}
          </span>
        )}
      </div>
    </div>
  );
}
