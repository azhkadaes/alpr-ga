import { createFileRoute } from "@tanstack/react-router";
import { AlertCircle, ArrowDown, ArrowUp, ArrowUpDown, Download, Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { ConfidenceValue, DecisionBadge, WhitelistBadge } from "@/components/anpr/indicators";
import { Button } from "@/components/ui/button";
import { DateRangePicker } from "@/components/ui/date-range-picker";
import { Pagination } from "@/components/ui/pagination";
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
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAnpr } from "@/lib/anpr/store";
import { api, type LogQuery } from "@/lib/anpr/api";
import { SnapshotImage } from "@/components/anpr/snapshot-image";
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

type SortButtonProps = {
  label: string;
  sortKey: SortKey;
  active: boolean;
  direction: "asc" | "desc";
  onSort: (key: SortKey) => void;
};

function SortButton({ label, sortKey, active, direction, onSort }: SortButtonProps) {
  const order = direction === "asc" ? "menaik" : "menurun";
  return (
    <button
      type="button"
      onClick={() => onSort(sortKey)}
      className="inline-flex min-h-11 items-center gap-1.5 font-medium hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
      aria-label={`Urutkan berdasarkan ${label}${active ? `, saat ini ${order}` : ""}`}
      aria-pressed={active}
    >
      {label}
      {active ? (
        direction === "asc" ? (
          <ArrowUp className="size-3.5" aria-hidden />
        ) : (
          <ArrowDown className="size-3.5" aria-hidden />
        )
      ) : (
        <ArrowUpDown className="size-3.5" aria-hidden />
      )}
    </button>
  );
}

function LogsPage() {
  const { hydrated, revision } = useAnpr();
  const [rows, setRows] = useState<AccessLog[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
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
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [detailRequest, setDetailRequest] = useState(0);

  const filters = useMemo<LogQuery>(() => {
    const next: LogQuery = {
      order: sort.dir,
      sort:
        sort.key === "confidenceOcr"
          ? "confidence_ocr"
          : sort.key === "responseMs"
            ? "response_ms"
            : sort.key,
      page,
      pageSize: PAGE_SIZE,
    };
    const normalizedQuery = query.trim();
    if (normalizedQuery) next.q = normalizedQuery;
    if (decision !== "all") next.decision = decision;
    if (from) next.dateFrom = from;
    if (to) next.dateTo = to;
    return next;
  }, [query, decision, from, to, sort, page]);
  useEffect(() => {
    let active = true;
    api
      .listLogs(filters)
      .then((result) => {
        if (active) {
          setRows(result.items);
          setTotal(result.total);
          setError("");
        }
      })
      .catch((e) => {
        if (active) {
          setRows([]);
          setTotal(0);
          setError(e instanceof Error ? e.message : "Log akses tidak dapat dimuat.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filters, revision, reload]);

  const detailId = detail?.id;
  useEffect(() => {
    if (detailId === undefined) return;
    let active = true;
    setDetailLoading(true);
    setDetailError("");
    api
      .getLog(detailId)
      .then((result) => {
        if (active) setDetail(result);
      })
      .catch((e) => {
        if (active) {
          setDetailError(e instanceof Error ? e.message : "Detail log tidak dapat dimuat.");
        }
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => {
      active = false;
    };
  }, [detailId, detailRequest]);

  function openDetail(log: AccessLog) {
    setDetail(log);
    setDetailLoading(true);
    setDetailError("");
    setDetailRequest((request) => request + 1);
  }

  function closeDetail() {
    setDetail(null);
    setDetailError("");
  }
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const current = Math.min(page, totalPages);
  const hasFilters = Boolean(query.trim() || decision !== "all" || from || to);
  const rangeStart = total ? (current - 1) * PAGE_SIZE + 1 : 0;
  const rangeEnd = Math.min(current * PAGE_SIZE, total);

  function sortBy(key: SortKey) {
    setSort((s) => ({ key, dir: s.key === key && s.dir === "desc" ? "asc" : "desc" }));
    setPage(1);
  }

  function exportCsv() {
    const a = document.createElement("a");
    a.href = api.exportLogsUrl(filters);
    a.click();
  }

  function resetFilters() {
    setQuery("");
    setDecision("all");
    setFrom("");
    setTo("");
    setPage(1);
  }

  return (
    <AppShell title="Log Akses" subtitle="Riwayat keputusan akses gerbang">
      <div className="flex flex-col gap-4">
        {error && (
          <div
            className="flex flex-col gap-3 rounded-xl border border-danger/40 bg-danger-muted p-4 sm:flex-row sm:items-center sm:justify-between"
            role="alert"
          >
            <div className="flex items-start gap-2.5 text-sm">
              <AlertCircle className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden />
              <div>
                <p className="font-semibold text-foreground">Log akses gagal dimuat</p>
                <p className="mt-0.5 text-muted-foreground">{error}</p>
              </div>
            </div>
            <Button
              variant="outline"
              onClick={() => setReload((value) => value + 1)}
              className="shrink-0"
            >
              Coba lagi
            </Button>
          </div>
        )}
        <section className="rounded-xl border bg-card p-4" aria-label="Filter log akses">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-1"></div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_170px_minmax(240px,auto)_auto]">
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
            <div className="flex flex-col gap-1.5 sm:col-span-2 xl:col-span-1">
              <Label htmlFor="log-date-range">Rentang tanggal</Label>
              <DateRangePicker
                id="log-date-range"
                from={from}
                to={to}
                onChange={(dateFrom, dateTo) => {
                  setFrom(dateFrom);
                  setTo(dateTo);
                  setPage(1);
                }}
              />
            </div>
            <div className="flex items-end gap-2 sm:col-span-2 xl:col-span-1">
              {hasFilters && (
                <Button variant="ghost" onClick={resetFilters} className="gap-1.5">
                  <X className="size-4" aria-hidden />
                  Reset
                </Button>
              )}
              <Button
                variant="outline"
                onClick={exportCsv}
                className="flex-1 gap-1.5 sm:flex-none"
                disabled={!total || loading}
              >
                <Download className="size-4" aria-hidden />
                Ekspor CSV
              </Button>
            </div>
          </div>
        </section>

        <div className="rounded-xl border bg-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
            <h2 className="text-sm font-semibold">Daftar Log</h2>
            <p className="text-sm text-muted-foreground">
              {loading
                ? "Memuat…"
                : total
                  ? `${rangeStart}–${rangeEnd} dari ${total} entri`
                  : "0 entri"}
            </p>
          </div>

          <p className="border-b px-4 py-2 text-xs text-muted-foreground sm:hidden">
            Geser tabel ke samping untuk melihat kolom lainnya.
          </p>
          <div className="overflow-x-auto">
            <Table className="min-w-[620px]">
              <TableHeader>
                <TableRow>
                  <TableHead className="hidden w-16 sm:table-cell">ID</TableHead>
                  <TableHead>
                    <SortButton
                      label="Waktu"
                      sortKey="timestamp"
                      active={sort.key === "timestamp"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead>
                    <SortButton
                      label="Pelat"
                      sortKey="plate"
                      active={sort.key === "plate"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead className="hidden md:table-cell">
                    <SortButton
                      label="Confidence OCR"
                      sortKey="confidenceOcr"
                      active={sort.key === "confidenceOcr"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead className="hidden lg:table-cell">Whitelist</TableHead>
                  <TableHead>Keputusan</TableHead>
                  <TableHead className="hidden sm:table-cell">
                    <SortButton
                      label="Latency"
                      sortKey="responseMs"
                      active={sort.key === "responseMs"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {loading ? (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="py-10 text-center text-sm text-muted-foreground"
                      role="status"
                    >
                      Memuat riwayat log akses…
                    </TableCell>
                  </TableRow>
                ) : (
                  rows.map((log) => (
                    <TableRow
                      key={log.id}
                      tabIndex={0}
                      role="button"
                      aria-label={`Buka detail akses ${log.plate}, keputusan ${log.decision}`}
                      aria-haspopup="dialog"
                      onClick={() => openDetail(log)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          openDetail(log);
                        }
                      }}
                      className="cursor-pointer"
                    >
                      <TableCell className="hidden font-mono text-muted-foreground sm:table-cell">
                        #{log.id}
                      </TableCell>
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
                  ))
                )}
                {!loading && !error && hydrated && rows.length === 0 && (
                  <TableRow>
                    <TableCell
                      colSpan={7}
                      className="py-10 text-center text-sm text-muted-foreground"
                    >
                      {total === 0 && !hasFilters
                        ? "Belum ada log akses."
                        : "Tidak ada data yang sesuai dengan filter."}
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>

          {totalPages > 1 && (
            <div className="flex flex-col items-center justify-between gap-3 border-t px-4 py-3 sm:flex-row">
              <p className="text-sm text-muted-foreground">
                Halaman {current} dari {totalPages}
              </p>
              <Pagination currentPage={current} totalPages={totalPages} onPageChange={setPage} />
            </div>
          )}
        </div>
      </div>

      <Sheet open={Boolean(detail)} onOpenChange={(open) => !open && closeDetail()}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-md">
          {detail && (
            <>
              <SheetHeader>
                <SheetTitle className="font-mono tracking-widest">{detail.plate}</SheetTitle>
                <SheetDescription>{formatDateTime(detail.timestamp)}</SheetDescription>
              </SheetHeader>
              <div className="flex flex-col gap-4 px-4 pb-6">
                {detailLoading && (
                  <p className="text-sm text-muted-foreground" role="status" aria-live="polite">
                    Memuat detail log…
                  </p>
                )}
                {detailError && (
                  <div className="flex flex-col gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3">
                    <p className="text-sm text-destructive" role="alert">
                      Detail log gagal dimuat: {detailError}
                    </p>
                    <Button
                      type="button"
                      variant="outline"
                      className="self-start"
                      onClick={() => {
                        setDetailLoading(true);
                        setDetailRequest((request) => request + 1);
                      }}
                    >
                      Coba lagi
                    </Button>
                  </div>
                )}
                <SnapshotImage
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
