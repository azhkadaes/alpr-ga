import { createFileRoute } from "@tanstack/react-router";
import {
  AlertCircle,
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Search,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/app-shell";
import { ConfidenceValue, DecisionBadge } from "@/components/anpr/indicators";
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
import { api, type AccessLogQuery } from "@/lib/anpr/api";
import { failureLabel, ownerOrFailureLabel } from "@/lib/anpr/monitor-labels";
import { SnapshotImage } from "@/components/anpr/snapshot-image";
import { REASON_LABEL, type Passage } from "@/lib/anpr/types";
import { formatDateTime, percent } from "@/lib/format";

export const Route = createFileRoute("/access-log")({
  head: () => ({
    meta: [
      { title: "Log Akses — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Riwayat perlintasan gerbang: pelat terkonfirmasi, confidence OCR, keputusan akses, kegagalan pengenalan, dan latensi perlintasan.",
      },
      { property: "og:title", content: "Log Akses — Gerbang OIKN" },
      {
        property: "og:description",
        content: "Riwayat perlintasan dan keputusan akses gerbang dengan pencarian dan filter.",
      },
    ],
  }),
  component: AccessLogPage,
});

const PAGE_SIZE = 10;
type SortKey = NonNullable<AccessLogQuery["sort"]>;
type DecisionFilter = "all" | NonNullable<AccessLogQuery["accessDecision"]>;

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

function latencyLabel(passage: Passage): string {
  if (passage.passageLatencyMs !== null) return `${passage.passageLatencyMs} ms`;
  // Only an access decision is marked displayed, so a recognition failure never has a passage latency.
  return passage.accessDecision === null ? "—" : "Belum ditampilkan";
}

function AccessLogPage() {
  const { hydrated, revision } = useAnpr();
  const [rows, setRows] = useState<Passage[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [reload, setReload] = useState(0);
  const [query, setQuery] = useState("");
  const [decision, setDecision] = useState<DecisionFilter>("all");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: "asc" | "desc" }>({
    key: "crossed_at",
    dir: "desc",
  });
  const [page, setPage] = useState(1);
  const [detail, setDetail] = useState<Passage | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [detailRequest, setDetailRequest] = useState(0);

  const filters = useMemo<AccessLogQuery>(() => {
    const next: AccessLogQuery = { order: sort.dir, sort: sort.key, page, pageSize: PAGE_SIZE };
    const normalizedQuery = query.trim();
    if (normalizedQuery) next.q = normalizedQuery;
    if (decision !== "all") next.accessDecision = decision;
    if (from) next.dateFrom = from;
    if (to) next.dateTo = to;
    return next;
  }, [query, decision, from, to, sort, page]);
  useEffect(() => {
    let active = true;
    api
      .accessLog(filters)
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
      .passage(detailId)
      .then((result) => {
        if (active) setDetail(result);
      })
      .catch((e) => {
        if (active) {
          setDetailError(e instanceof Error ? e.message : "Detail perlintasan tidak dapat dimuat.");
        }
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => {
      active = false;
    };
  }, [detailId, detailRequest]);

  function openDetail(passage: Passage) {
    setDetail(passage);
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

  function resetFilters() {
    setQuery("");
    setDecision("all");
    setFrom("");
    setTo("");
    setPage(1);
  }

  return (
    <AppShell title="Log Akses" subtitle="Riwayat perlintasan dan keputusan akses gerbang">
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
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(0,1fr)_220px_minmax(240px,auto)_auto]">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="access-log-search">Cari pelat / pemilik</Label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                  aria-hidden
                />
                <Input
                  id="access-log-search"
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
              <Label htmlFor="access-log-decision">Keputusan akses</Label>
              <Select
                value={decision}
                onValueChange={(v) => {
                  setDecision(v as DecisionFilter);
                  setPage(1);
                }}
              >
                <SelectTrigger id="access-log-decision">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Semua</SelectItem>
                  <SelectItem value="Diterima">Diterima</SelectItem>
                  <SelectItem value="Ditolak">Ditolak</SelectItem>
                  <SelectItem value="none">Perlu verifikasi manual</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5 sm:col-span-2 xl:col-span-1">
              <Label htmlFor="access-log-date-range">Rentang tanggal</Label>
              <DateRangePicker
                id="access-log-date-range"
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
            </div>
          </div>
        </section>

        <div className="rounded-xl border bg-card">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3">
            <h2 className="text-sm font-semibold">Daftar Perlintasan</h2>
            <p className="text-sm text-muted-foreground">
              {loading
                ? "Memuat…"
                : total
                  ? `${rangeStart}–${rangeEnd} dari ${total} perlintasan`
                  : "0 perlintasan"}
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
                      sortKey="crossed_at"
                      active={sort.key === "crossed_at"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead>
                    <SortButton
                      label="Pelat"
                      sortKey="confirmed_plate"
                      active={sort.key === "confirmed_plate"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead className="hidden md:table-cell">
                    <SortButton
                      label="Confidence OCR"
                      sortKey="confidence_ocr"
                      active={sort.key === "confidence_ocr"}
                      direction={sort.dir}
                      onSort={sortBy}
                    />
                  </TableHead>
                  <TableHead>Keputusan akses</TableHead>
                  <TableHead className="hidden sm:table-cell">
                    <SortButton
                      label="Latensi"
                      sortKey="passage_latency_ms"
                      active={sort.key === "passage_latency_ms"}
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
                      colSpan={6}
                      className="py-10 text-center text-sm text-muted-foreground"
                      role="status"
                    >
                      Memuat log akses…
                    </TableCell>
                  </TableRow>
                ) : (
                  rows.map((passage) => (
                    <TableRow
                      key={passage.id}
                      tabIndex={0}
                      role="button"
                      aria-label={`Buka detail perlintasan #${passage.id}, ${
                        passage.confirmedPlate ?? "tanpa pelat terkonfirmasi"
                      }, ${passage.accessDecision ?? "perlu verifikasi manual"}`}
                      aria-haspopup="dialog"
                      onClick={() => openDetail(passage)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          openDetail(passage);
                        }
                      }}
                      className="cursor-pointer"
                    >
                      <TableCell className="hidden font-mono text-muted-foreground sm:table-cell">
                        #{passage.id}
                      </TableCell>
                      <TableCell className="whitespace-nowrap font-mono text-sm tabular">
                        {formatDateTime(passage.crossedAt)}
                      </TableCell>
                      <TableCell className="font-mono font-semibold">
                        <span className="whitespace-nowrap">
                          {passage.confirmedPlate ?? "Tanpa pelat"}
                        </span>
                        <span
                          className={
                            passage.accessDecision === null
                              ? "block font-sans text-xs font-normal text-warning"
                              : "block font-sans text-xs font-normal text-muted-foreground"
                          }
                        >
                          {ownerOrFailureLabel(passage)}
                        </span>
                      </TableCell>
                      <TableCell className="hidden md:table-cell">
                        {passage.confidenceOcr === null ? (
                          <span className="text-muted-foreground">—</span>
                        ) : (
                          <ConfidenceValue value={passage.confidenceOcr} />
                        )}
                      </TableCell>
                      <TableCell>
                        <DecisionBadge decision={passage.accessDecision} />
                      </TableCell>
                      <TableCell className="hidden whitespace-nowrap font-mono text-sm tabular sm:table-cell">
                        {latencyLabel(passage)}
                      </TableCell>
                    </TableRow>
                  ))
                )}
                {!loading && !error && hydrated && rows.length === 0 && (
                  <TableRow>
                    <TableCell
                      colSpan={6}
                      className="py-10 text-center text-sm text-muted-foreground"
                    >
                      {total === 0 && !hasFilters
                        ? "Belum ada perlintasan di log akses."
                        : "Tidak ada perlintasan yang sesuai dengan filter."}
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
                <SheetTitle className="font-mono tracking-widest">
                  {detail.confirmedPlate ?? "Tanpa pelat terkonfirmasi"}
                </SheetTitle>
                <SheetDescription>{formatDateTime(detail.crossedAt)}</SheetDescription>
              </SheetHeader>
              <div className="flex flex-col gap-4 px-4 pb-6">
                {detailLoading && (
                  <p className="text-sm text-muted-foreground" role="status" aria-live="polite">
                    Memuat detail perlintasan…
                  </p>
                )}
                {detailError && (
                  <div className="flex flex-col gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3">
                    <p className="text-sm text-destructive" role="alert">
                      Detail perlintasan gagal dimuat: {detailError}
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
                  src={detail.snapshotUrl ?? ""}
                  alt={`Snapshot perlintasan #${detail.id}`}
                  className="aspect-[16/9] w-full rounded-lg object-cover"
                />
                <DecisionBadge decision={detail.accessDecision} className="self-start" />
                {detail.accessDecision !== null && detail.reason !== null ? (
                  <p className="text-sm text-muted-foreground">{REASON_LABEL[detail.reason]}</p>
                ) : (
                  <div className="flex gap-2.5 rounded-lg bg-warning-muted p-3 text-sm text-warning">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
                    <p>
                      {failureLabel(detail.failureType, detail.unconfirmedReason)} Tidak ada
                      keputusan akses otomatis; periksa snapshot dan tangani perlintasan ini secara
                      manual.
                    </p>
                  </div>
                )}
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  {[
                    ["ID Perlintasan", `#${detail.id}`],
                    ["Kamera", detail.cameraId],
                    [
                      "Confidence OCR",
                      detail.confidenceOcr === null ? "—" : percent(detail.confidenceOcr),
                    ],
                    [
                      "Confidence Deteksi",
                      detail.confidenceDetection === null
                        ? "—"
                        : percent(detail.confidenceDetection),
                    ],
                    [
                      "Pemilik",
                      detail.ownerName ?? (detail.accessDecision ? "Tidak terdaftar" : "—"),
                    ],
                    ["Latensi perlintasan", latencyLabel(detail)],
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
