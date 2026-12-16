import { createFileRoute } from "@tanstack/react-router";
import { AlertCircle, ArrowDown, ArrowUp, ArrowUpDown, Search, X } from "lucide-react";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";

import { AppShell, PageHeader } from "@/components/app-shell";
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
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAnpr } from "@/lib/anpr/store";
import { api, type AccessLogQuery } from "@/lib/anpr/api";
import { latencyLabel, ownerOrFailureLabel, plateLabel } from "@/lib/anpr/monitor-labels";
import { PassageDetail, PassageDetailSheet } from "@/components/anpr/passage-detail";
import type { Passage } from "@/lib/anpr/types";
import { formatDateTime, rowRange } from "@/lib/format";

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
      className="inline-flex min-h-11 items-center gap-1.5 whitespace-nowrap font-semibold hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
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

// From this width the detail fits beside the table; below it, it opens over the page.
const WIDE = "(min-width: 1280px)";

function useWideScreen(): boolean {
  return useSyncExternalStore(
    (onChange) => {
      const query = window.matchMedia(WIDE);
      query.addEventListener("change", onChange);
      return () => query.removeEventListener("change", onChange);
    },
    () => window.matchMedia(WIDE).matches,
    () => false,
  );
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
  const wide = useWideScreen();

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

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const current = Math.min(page, totalPages);
  const hasFilters = Boolean(query.trim() || decision !== "all" || from || to);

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
    <AppShell>
      <PageHeader title="Log Akses" summary="Riwayat perlintasan dan keputusan akses gerbang" />
      <div className="flex flex-col gap-4">
        {error && (
          <div
            className="flex flex-col gap-3 rounded-lg border border-danger-border bg-danger-muted p-4 sm:flex-row sm:items-center sm:justify-between"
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
        <section aria-label="Filter log akses">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,20rem)_14rem_16rem_auto]">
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
                  className="pl-9"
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
            <div className="flex flex-col gap-1.5 sm:col-span-2 lg:col-span-1">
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
            <div className="flex items-end gap-2 sm:col-span-2 lg:col-span-1">
              {hasFilters && (
                <Button variant="ghost" onClick={resetFilters} className="gap-1.5">
                  <X className="size-4" aria-hidden />
                  Reset
                </Button>
              )}
            </div>
          </div>
        </section>

        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_auto]">
          <div className="min-w-0 rounded-lg border bg-card">
            <p className="border-b px-4 py-2 text-xs text-muted-foreground sm:hidden">
              Geser tabel ke samping untuk melihat kolom lainnya.
            </p>
            <div className="overflow-x-auto">
              <Table className="min-w-[620px]">
                <TableHeader>
                  <TableRow>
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
                        colSpan={5}
                        className="py-10 text-center text-muted-foreground"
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
                        aria-haspopup={wide ? undefined : "dialog"}
                        data-state={detail?.id === passage.id ? "selected" : undefined}
                        onClick={() => setDetail(passage)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            setDetail(passage);
                          }
                        }}
                        className="cursor-pointer"
                      >
                        <TableCell className="tabular whitespace-nowrap">
                          {formatDateTime(passage.crossedAt)}
                        </TableCell>
                        <TableCell>
                          <span className="tabular whitespace-nowrap font-semibold">
                            {plateLabel(passage)}
                          </span>
                          <span
                            className={
                              passage.accessDecision === null
                                ? "block text-sm text-warning"
                                : "block text-sm text-muted-foreground"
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
                        <TableCell className="hidden tabular whitespace-nowrap sm:table-cell">
                          {latencyLabel(passage)}
                        </TableCell>
                      </TableRow>
                    ))
                  )}
                  {!loading && !error && hydrated && rows.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={5} className="py-10 text-center text-muted-foreground">
                        {total === 0 && !hasFilters
                          ? "Belum ada perlintasan di log akses."
                          : "Tidak ada perlintasan yang sesuai dengan filter."}
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t px-4 py-3">
              <p className="tabular text-sm text-muted-foreground" role="status">
                {loading ? "Memuat…" : rowRange(current, PAGE_SIZE, total, "perlintasan")}
              </p>
              <Pagination currentPage={current} totalPages={totalPages} onPageChange={setPage} />
            </div>
          </div>
          {wide && detail && (
            <aside
              aria-label="Detail perlintasan"
              className="sticky top-21 max-h-[calc(100dvh-6.5rem)] w-96 overflow-y-auto rounded-lg border bg-card p-4"
            >
              <div className="mb-3 flex items-center justify-between">
                <p className="font-display text-lg">Detail perlintasan</p>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Tutup detail"
                  onClick={() => setDetail(null)}
                >
                  <X aria-hidden />
                </Button>
              </div>
              <PassageDetail key={detail.id} passage={detail} />
            </aside>
          )}
        </div>
      </div>

      {!wide && <PassageDetailSheet passage={detail} onClose={() => setDetail(null)} />}
    </AppShell>
  );
}
