import { createFileRoute } from "@tanstack/react-router";
import { ArrowUpDown, Download, Search, X } from "lucide-react";
import { useMemo, useState } from "react";

import { AppShell } from "@/components/app-shell";
import {
  ConfidenceValue,
  DecisionBadge,
  OverrideBadge,
  WhitelistBadge,
} from "@/components/anpr/indicators";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAnpr } from "@/lib/anpr/store";
import { REASON_LABEL, type AccessLog } from "@/lib/anpr/types";
import { formatDateTime, percent } from "@/lib/format";

export const Route = createFileRoute("/logs")({
  head: () => ({
    meta: [
      { title: "Log Akses — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Riwayat lengkap keputusan akses gerbang: pelat, confidence OCR, verifikasi whitelist, alasan penolakan, dan waktu respons.",
      },
      { property: "og:title", content: "Log Akses — Gerbang OIKN" },
      {
        property: "og:description",
        content: "Riwayat keputusan akses gerbang dengan pencarian, filter, dan ekspor CSV.",
      },
    ],
  }),
  component: LogsPage,
});

const PAGE_SIZE = 10;
type SortKey = "timestamp" | "plate" | "confidenceOcr" | "responseMs";

function toCsv(rows: AccessLog[]): string {
  const head = [
    "id", "inference_id", "timestamp", "plate", "owner", "confidence_ocr",
    "confidence_detection", "whitelist_verified", "decision", "reason", "response_ms", "camera_id",
    "guard_override", "overridden_at", "original_decision", "original_reason",
  ];
  const body = rows.map((r) =>
    [
      r.id, r.inferenceId, r.timestamp, r.plate, r.ownerName ?? "", r.confidenceOcr,
      r.confidenceDetection, r.whitelistVerified, r.decision, r.reason, r.responseMs, r.cameraId,
      Boolean(r.overridden), r.overriddenAt ?? "", r.originalDecision ?? "", r.originalReason ?? "",
    ]
      .map((v) => `"${String(v).replace(/"/g, '""')}"`)
      .join(","),
  );
  return [head.join(","), ...body].join("\n");
}

function LogsPage() {
  const { logs, hydrated } = useAnpr();
  const [query, setQuery] = useState("");
  const [decision, setDecision] = useState<"all" | "Diterima" | "Ditolak">("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({
    key: "timestamp",
    dir: "desc",
  });
  const [page, setPage] = useState(1);
  const [detail, setDetail] = useState<AccessLog | null>(null);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const fromTs = from ? new Date(`${from}T00:00:00`).getTime() : null;
    const toTs = to ? new Date(`${to}T23:59:59`).getTime() : null;

    const rows = logs.filter((l) => {
      const ts = new Date(l.timestamp).getTime();
      if (q && !l.plate.toLowerCase().includes(q) && !(l.ownerName ?? "").toLowerCase().includes(q))
        return false;
      if (decision !== "all" && l.decision !== decision) return false;
      if (fromTs !== null && ts < fromTs) return false;
      if (toTs !== null && ts > toTs) return false;
      return true;
    });

    return rows.sort((a, b) => {
      const dir = sort.dir === "asc" ? 1 : -1;
      if (sort.key === "plate") return a.plate.localeCompare(b.plate) * dir;
      if (sort.key === "timestamp")
        return (new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()) * dir;
      return (a[sort.key] - b[sort.key]) * dir;
    });
  }, [logs, query, decision, from, to, sort]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, totalPages);
  const rows = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);
  const hasFilters = Boolean(query || decision !== "all" || from || to);

  function sortBy(key: SortKey) {
    setSort((s) => ({ key, dir: s.key === key && s.dir === "desc" ? "asc" : "desc" }));
    setPage(1);
  }

  function exportCsv() {
    const blob = new Blob([toCsv(filtered)], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `log-akses-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function resetFilters() {
    setQuery("");
    setDecision("all");
    setFrom("");
    setTo("");
    setPage(1);
  }

  const SortButton = ({ label, k }: { label: string; k: SortKey }) => (
    <button
      type="button"
      onClick={() => sortBy(k)}
      className="inline-flex items-center gap-1 font-medium hover:text-foreground"
      aria-label={`Urutkan berdasarkan ${label}`}
    >
      {label}
      <ArrowUpDown className="size-3" aria-hidden />
    </button>
  );

  return (
    <AppShell title="Log Akses" subtitle="Riwayat keputusan akses gerbang">
      <div className="flex flex-col gap-4">
        <div className="rounded-xl border bg-card p-4">
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_170px_150px_150px_auto]">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="log-search">Cari pelat / pemilik</Label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden
                />
                <Input
                  id="log-search"
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value);
                    setPage(1);
                  }}
                  placeholder="KT 1234 US"
                  className="pl-9 font-mono"
                />
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="log-decision">Keputusan</Label>
              <Select
                value={decision}
                onValueChange={(v) => {
                  setDecision(v as typeof decision);
                  setPage(1);
                }}
              >
                <SelectTrigger id="log-decision">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Semua</SelectItem>
                  <SelectItem value="Diterima">Diterima</SelectItem>
                  <SelectItem value="Ditolak">Ditolak</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="log-from">Dari tanggal</Label>
              <Input id="log-from" type="date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="log-to">Sampai tanggal</Label>
              <Input id="log-to" type="date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} />
            </div>
            <div className="flex items-end gap-2">
              {hasFilters && (
                <Button variant="ghost" onClick={resetFilters} className="gap-1.5">
                  <X className="size-4" aria-hidden />
                  Reset
                </Button>
              )}
              <Button variant="outline" onClick={exportCsv} className="gap-1.5" disabled={!filtered.length}>
                <Download className="size-4" aria-hidden />
                CSV
              </Button>
            </div>
          </div>
        </div>

        <div className="rounded-xl border bg-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
            <h2 className="text-sm font-semibold">Daftar Log</h2>
            <p className="text-sm text-muted-foreground">
              {filtered.length} entri{hasFilters ? ` (dari ${logs.length})` : ""}
            </p>
          </div>

          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-16">ID</TableHead>
                  <TableHead><SortButton label="Waktu" k="timestamp" /></TableHead>
                  <TableHead><SortButton label="Pelat" k="plate" /></TableHead>
                  <TableHead className="hidden md:table-cell">
                    <SortButton label="Confidence OCR" k="confidenceOcr" />
                  </TableHead>
                  <TableHead className="hidden lg:table-cell">Whitelist</TableHead>
                  <TableHead>Keputusan</TableHead>
                  <TableHead className="hidden sm:table-cell">
                    <SortButton label="Latency" k="responseMs" />
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rows.map((log) => (
                  <TableRow
                    key={log.id}
                    tabIndex={0}
                    role="button"
                    onClick={() => setDetail(log)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        setDetail(log);
                      }
                    }}
                    className="cursor-pointer"
                  >
                    <TableCell className="font-mono text-muted-foreground">#{log.id}</TableCell>
                    <TableCell className="whitespace-nowrap font-mono text-sm tabular">
                      {formatDateTime(log.timestamp)}
                    </TableCell>
                    <TableCell className="whitespace-nowrap font-mono font-semibold">
                      {log.plate}
                      <span className="block text-xs font-normal text-muted-foreground">
                        {log.ownerName ?? "Tidak terdaftar"}
                      </span>
                    </TableCell>
                    <TableCell className="hidden md:table-cell">
                      <ConfidenceValue value={log.confidenceOcr} />
                    </TableCell>
                    <TableCell className="hidden lg:table-cell">
                      <WhitelistBadge verified={log.whitelistVerified} />
                    </TableCell>
                    <TableCell>
                      <DecisionBadge decision={log.decision} />
                    </TableCell>
                    <TableCell className="hidden font-mono text-sm tabular sm:table-cell">
                      {log.responseMs} ms
                    </TableCell>
                  </TableRow>
                ))}
                {hydrated && rows.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={7} className="py-10 text-center text-sm text-muted-foreground">
                      {logs.length === 0
                        ? "Belum ada log akses."
                        : "Tidak ada data yang sesuai dengan filter."}
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between gap-3 border-t px-4 py-3">
              <p className="text-sm text-muted-foreground">
                Halaman {current} dari {totalPages}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage(current - 1)}
                  disabled={current <= 1}
                >
                  Sebelumnya
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setPage(current + 1)}
                  disabled={current >= totalPages}
                >
                  Berikutnya
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>

      <Sheet open={Boolean(detail)} onOpenChange={(open) => !open && setDetail(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-md">
          {detail && (
            <>
              <SheetHeader>
                <SheetTitle className="font-mono tracking-widest">{detail.plate}</SheetTitle>
                <SheetDescription>{formatDateTime(detail.timestamp)}</SheetDescription>
              </SheetHeader>
              <div className="flex flex-col gap-4 px-4 pb-6">
                <img
                  src={detail.snapshotUrl}
                  alt={`Snapshot untuk pelat ${detail.plate}`}
                  className="aspect-[16/9] w-full rounded-lg object-cover"
                />
                <DecisionBadge decision={detail.decision} className="self-start" />
                <p className="text-sm text-muted-foreground">{REASON_LABEL[detail.reason]}</p>
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  {[
                    ["Log ID", `#${detail.id}`],
                    ["Inference ID", `#${detail.inferenceId}`],
                    ["Confidence OCR", percent(detail.confidenceOcr)],
                    ["Confidence Deteksi", percent(detail.confidenceDetection)],
                    ["Pemilik", detail.ownerName ?? "Tidak terdaftar"],
                    ["Whitelist", detail.whitelistVerified ? "Terdaftar" : "Tidak ada"],
                    ["Latency", `${detail.responseMs} ms`],
                    ["Kamera", detail.cameraId],
                  ].map(([k, v]) => (
                    <div key={k} className="rounded-lg bg-surface p-3">
                      <dt className="text-xs text-muted-foreground">{k}</dt>
                      <dd className="font-medium">{v}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
    </AppShell>
  );
}
