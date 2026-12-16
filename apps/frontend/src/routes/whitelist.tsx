import { createFileRoute } from "@tanstack/react-router";
import {
  CheckCircle2,
  MinusCircle,
  Pencil,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";

import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/anpr/indicators";
import { Pagination } from "@/components/ui/pagination";
import { Button } from "@/components/ui/button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ApiError } from "@/lib/anpr/api";
import { useAnpr } from "@/lib/anpr/store";
import { PLATE_HINT, plateError, plateKey } from "@/lib/anpr/plate";
import type { WhitelistEntry } from "@/lib/anpr/types";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/whitelist")({
  head: () => ({
    meta: [
      { title: "Whitelist Kendaraan — Gerbang OIKN" },
      {
        name: "description",
        content:
          "Kelola daftar kendaraan yang berhak masuk gerbang: tambah, ubah, aktifkan, dan hapus pelat terdaftar.",
      },
      { property: "og:title", content: "Whitelist Kendaraan — Gerbang OIKN" },
      {
        property: "og:description",
        content: "Manajemen data kendaraan terdaftar untuk kontrol akses gerbang otomatis.",
      },
    ],
  }),
  component: WhitelistPage,
});

interface FormState {
  nomorPelat: string;
  namaPemilik: string;
  catatan: string;
  status: boolean;
}

const EMPTY: FormState = { nomorPelat: "", namaPemilik: "", catatan: "", status: true };
const PAGE_SIZE = 10;

function WhitelistPage() {
  const {
    user,
    whitelist,
    addWhitelist,
    updateWhitelist,
    removeWhitelist,
    restoreWhitelist,
    toggleWhitelist,
    plateExists,
  } = useAnpr();
  const canManage = user.role === "admin";

  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<WhitelistEntry | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [toDelete, setToDelete] = useState<WhitelistEntry | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [pendingToggles, setPendingToggles] = useState<Set<number>>(() => new Set());

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return whitelist.filter(
      (w) =>
        !q ||
        plateKey(w.nomorPelat).includes(plateKey(q)) ||
        w.namaPemilik.toLowerCase().includes(q),
    );
  }, [whitelist, search]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const visibleEntries = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);
  const firstVisible = filtered.length ? (currentPage - 1) * PAGE_SIZE + 1 : 0;
  const lastVisible = Math.min(currentPage * PAGE_SIZE, filtered.length);

  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);

  const stats = useMemo(
    () => ({
      total: whitelist.length,
      aktif: whitelist.filter((w) => w.status).length,
      nonaktif: whitelist.filter((w) => !w.status).length,
    }),
    [whitelist],
  );

  function updateField<K extends keyof FormState>(field: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [field]: value }));
    setErrors((current) => {
      if (!current[field]) return current;
      const next = { ...current };
      delete next[field];
      return next;
    });
  }

  function openCreate() {
    setEditing(null);
    setForm(EMPTY);
    setErrors({});
    setDialogOpen(true);
  }

  function openEdit(entry: WhitelistEntry) {
    setEditing(entry);
    setForm({
      nomorPelat: entry.nomorPelat,
      namaPemilik: entry.namaPemilik,
      catatan: entry.catatan ?? "",
      status: entry.status,
    });
    setErrors({});
    setDialogOpen(true);
  }

  function checkPlate(): string | null {
    return (
      plateError(form.nomorPelat) ??
      (plateExists(form.nomorPelat, editing?.id) ? "Nomor pelat sudah terdaftar." : null)
    );
  }

  function validate(): boolean {
    const next: Partial<Record<keyof FormState, string>> = {};
    const plateProblem = checkPlate();
    if (plateProblem) next.nomorPelat = plateProblem;

    if (!form.namaPemilik.trim()) next.namaPemilik = "Nama pemilik wajib diisi.";
    else if (form.namaPemilik.trim().length > 80) next.namaPemilik = "Maksimal 80 karakter.";
    if (form.catatan.length > 140) next.catatan = "Maksimal 140 karakter.";

    setErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validate()) return;
    const payload = {
      nomorPelat: form.nomorPelat.trim(),
      namaPemilik: form.namaPemilik.trim(),
      catatan: form.catatan.trim() || undefined,
      status: form.status,
    };
    setSaving(true);
    try {
      if (editing) {
        const saved = await updateWhitelist(editing.id, payload);
        toast.success(`${saved.nomorPelat} diperbarui`);
      } else {
        const saved = await addWhitelist(payload);
        toast.success(`${saved.nomorPelat} ditambahkan ke whitelist`);
      }
      setDialogOpen(false);
    } catch (error) {
      // The store shows the error; the form stays open and also marks the plate if that is what was refused.
      if (error instanceof ApiError && error.field === "nomor_pelat")
        setErrors((current) => ({ ...current, nomorPelat: error.message }));
    } finally {
      setSaving(false);
    }
  }

  async function handleToggle(entry: WhitelistEntry) {
    setPendingToggles((current) => new Set(current).add(entry.id));
    try {
      await toggleWhitelist(entry.id);
    } catch {
      /* Store displays the API error. */
    } finally {
      setPendingToggles((current) => {
        const next = new Set(current);
        next.delete(entry.id);
        return next;
      });
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    const entry = toDelete;
    setDeleting(true);
    try {
      await removeWhitelist(entry.id);
      setToDelete(null);
      toast.success(`${entry.nomorPelat} dihapus`, {
        action: {
          label: "Batalkan",
          onClick: () => {
            void restoreWhitelist(entry).catch(() => {});
          },
        },
      });
    } catch {
      /* Store displays the API error. */
    } finally {
      setDeleting(false);
    }
  }

  return (
    <AppShell
      title="Whitelist Kendaraan"
      subtitle="Kendaraan yang berhak melewati gerbang"
      actions={
        canManage ? (
          <Button
            onClick={openCreate}
            variant="outline"
            size="sm"
            aria-label="Tambah kendaraan ke whitelist"
            className="min-h-11 gap-2 rounded-lg font-medium shadow-none hover:shadow-none"
          >
            <Plus className="size-4" aria-hidden />
            <span className="sm:hidden">Tambah</span>
            <span className="hidden sm:inline">Tambah Kendaraan</span>
          </Button>
        ) : null
      }
    >
      <div className="flex flex-col gap-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard
            label="Total kendaraan"
            value={stats.total}
            icon={<Users className="size-4" aria-hidden />}
          />
          <StatCard
            label="Status aktif"
            value={stats.aktif}
            tone="success"
            icon={<ShieldCheck className="size-4" aria-hidden />}
          />
          <StatCard
            label="Status nonaktif"
            value={stats.nonaktif}
            tone="warning"
            icon={<MinusCircle className="size-4" aria-hidden />}
          />
        </div>

        <div className="rounded-xl border bg-card">
          <div className="flex flex-wrap items-center gap-3 border-b px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold">Daftar Whitelist</h2>
              <p className="mt-0.5 text-xs text-muted-foreground" role="status" aria-live="polite">
                Menampilkan {filtered.length} dari {whitelist.length} kendaraan
              </p>
            </div>
            <div className="relative ml-auto w-full sm:w-64">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden
              />
              <Input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
                placeholder="Cari pelat atau pemilik..."
                aria-label="Cari kendaraan"
                className="pl-9"
              />
            </div>
          </div>

          <p className="border-b px-4 py-2 text-xs text-muted-foreground sm:hidden">
            Geser tabel ke samping untuk melihat kolom lainnya.
          </p>
          <div className="overflow-x-auto">
            <Table className="min-w-[620px]">
              <TableHeader>
                <TableRow>
                  <TableHead className="w-14">ID</TableHead>
                  <TableHead>Nomor Pelat</TableHead>
                  <TableHead>Nama Pemilik</TableHead>
                  <TableHead className="hidden lg:table-cell">Catatan</TableHead>
                  <TableHead>Status</TableHead>
                  {canManage && <TableHead className="text-right">Aksi</TableHead>}
                </TableRow>
              </TableHeader>
              <TableBody>
                {visibleEntries.map((entry) => (
                  <TableRow key={entry.id}>
                    <TableCell className="font-mono text-muted-foreground">#{entry.id}</TableCell>
                    <TableCell className="whitespace-nowrap font-mono font-semibold">
                      {entry.nomorPelat}
                    </TableCell>
                    <TableCell>{entry.namaPemilik}</TableCell>
                    <TableCell className="hidden max-w-56 truncate text-muted-foreground lg:table-cell">
                      {entry.catatan ?? "—"}
                    </TableCell>
                    <TableCell>
                      <button
                        type="button"
                        onClick={() => void handleToggle(entry)}
                        disabled={!canManage || pendingToggles.has(entry.id)}
                        aria-busy={pendingToggles.has(entry.id)}
                        aria-pressed={entry.status}
                        aria-label={
                          canManage
                            ? `${entry.status ? "Nonaktifkan" : "Aktifkan"} ${entry.nomorPelat}`
                            : `${entry.nomorPelat}: ${entry.status ? "Aktif" : "Nonaktif"}`
                        }
                        className={cn(
                          "inline-flex min-h-9 min-w-24 items-center justify-center gap-1.5 rounded-md border px-2 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:opacity-60 motion-reduce:transition-none",
                          entry.status
                            ? "border-success/30 bg-success-muted text-success hover:bg-success-muted/70"
                            : "border-border bg-muted text-muted-foreground hover:bg-muted/70",
                        )}
                      >
                        {entry.status ? (
                          <CheckCircle2 className="size-3.5" aria-hidden />
                        ) : (
                          <MinusCircle className="size-3.5" aria-hidden />
                        )}
                        {entry.status ? "Aktif" : "Nonaktif"}
                      </button>
                    </TableCell>
                    {canManage && (
                      <TableCell className="py-1">
                        <div className="flex justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="icon"
                            className="min-h-11 min-w-11"
                            onClick={() => openEdit(entry)}
                            aria-label={`Ubah data ${entry.nomorPelat}`}
                          >
                            <Pencil className="size-4" aria-hidden />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="min-h-11 min-w-11 text-danger hover:text-danger"
                            onClick={() => setToDelete(entry)}
                            aria-label={`Hapus ${entry.nomorPelat}`}
                          >
                            <Trash2 className="size-4" aria-hidden />
                          </Button>
                        </div>
                      </TableCell>
                    )}
                  </TableRow>
                ))}
                {filtered.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={canManage ? 6 : 5} className="px-4 py-12 text-center">
                      <div className="mx-auto flex max-w-sm flex-col items-center gap-2">
                        <div className="flex size-11 items-center justify-center rounded-full bg-muted text-muted-foreground">
                          <Search className="size-5" aria-hidden />
                        </div>
                        <p className="text-sm font-medium text-foreground">
                          {whitelist.length === 0
                            ? "Belum ada kendaraan terdaftar"
                            : "Kendaraan tidak ditemukan"}
                        </p>
                        <p className="text-sm text-muted-foreground">
                          {whitelist.length === 0
                            ? canManage
                              ? "Tambahkan kendaraan untuk mulai mengelola akses whitelist."
                              : "Hubungi Admin untuk mendaftarkan kendaraan."
                            : "Coba kata kunci lain atau bersihkan pencarian."}
                        </p>
                        {whitelist.length === 0 && canManage ? (
                          <Button variant="outline" onClick={openCreate} className="mt-2">
                            <Plus className="size-4" aria-hidden />
                            Tambah kendaraan
                          </Button>
                        ) : whitelist.length > 0 ? (
                          <Button
                            variant="ghost"
                            onClick={() => {
                              setSearch("");
                              setPage(1);
                            }}
                            className="mt-2"
                          >
                            Bersihkan pencarian
                          </Button>
                        ) : null}
                      </div>
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          {filtered.length > PAGE_SIZE && (
            <div className="flex flex-col gap-3 border-t px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-center text-sm text-muted-foreground sm:text-left">
                Menampilkan {firstVisible}–{lastVisible} dari {filtered.length} kendaraan
              </p>
              <Pagination
                currentPage={currentPage}
                totalPages={totalPages}
                onPageChange={setPage}
                className="mx-auto sm:mx-0"
              />
            </div>
          )}
        </div>
      </div>

      <Dialog
        open={dialogOpen}
        onOpenChange={(open) => {
          if (!saving) setDialogOpen(open);
        }}
      >
        <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-md">
          <form onSubmit={handleSubmit} noValidate>
            <DialogHeader>
              <DialogTitle>{editing ? "Ubah Kendaraan" : "Tambah Kendaraan"}</DialogTitle>
              <DialogDescription>
                Kendaraan aktif akan otomatis diterima saat confidence OCR memenuhi ambang batas.
              </DialogDescription>
            </DialogHeader>

            <div className="flex flex-col gap-4 py-4">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="nomorPelat">Nomor Pelat</Label>
                <Input
                  id="nomorPelat"
                  value={form.nomorPelat}
                  maxLength={15}
                  disabled={saving}
                  onChange={(e) => updateField("nomorPelat", e.target.value.toUpperCase())}
                  onBlur={() => {
                    const problem = form.nomorPelat.trim() ? checkPlate() : null;
                    if (problem) setErrors((current) => ({ ...current, nomorPelat: problem }));
                  }}
                  autoComplete="off"
                  placeholder="KT 1234 US"
                  className="font-mono uppercase"
                  aria-invalid={Boolean(errors.nomorPelat)}
                  aria-describedby={errors.nomorPelat ? "err-pelat" : "hint-pelat"}
                />
                {errors.nomorPelat ? (
                  <p id="err-pelat" role="alert" className="text-sm text-danger">
                    {errors.nomorPelat}
                  </p>
                ) : (
                  <p id="hint-pelat" className="text-sm text-muted-foreground">
                    {PLATE_HINT}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="namaPemilik">Nama Pemilik</Label>
                <Input
                  id="namaPemilik"
                  value={form.namaPemilik}
                  maxLength={80}
                  disabled={saving}
                  onChange={(e) => updateField("namaPemilik", e.target.value)}
                  placeholder="Budi Santoso"
                  aria-invalid={Boolean(errors.namaPemilik)}
                  aria-describedby={errors.namaPemilik ? "err-nama" : undefined}
                />
                {errors.namaPemilik && (
                  <p id="err-nama" className="text-sm text-danger">
                    {errors.namaPemilik}
                  </p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="catatan">Catatan (opsional)</Label>
                <Input
                  id="catatan"
                  value={form.catatan}
                  maxLength={140}
                  disabled={saving}
                  aria-invalid={Boolean(errors.catatan)}
                  aria-describedby={errors.catatan ? "err-catatan" : undefined}
                  onChange={(e) => updateField("catatan", e.target.value)}
                  placeholder="Kendaraan dinas"
                />
                {errors.catatan && (
                  <p id="err-catatan" className="text-sm text-danger">
                    {errors.catatan}
                  </p>
                )}
              </div>

              <div className="flex items-center justify-between rounded-lg border bg-surface px-3 py-2.5">
                <div>
                  <Label htmlFor="status" className="cursor-pointer">
                    Status aktif
                  </Label>
                  <p className="text-xs text-muted-foreground">
                    Nonaktif = akses ditolak di gerbang.
                  </p>
                </div>
                <Switch
                  id="status"
                  checked={form.status}
                  onCheckedChange={(v) => updateField("status", v)}
                  disabled={saving}
                />
              </div>
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setDialogOpen(false)}
                disabled={saving}
              >
                Batal
              </Button>
              <Button type="submit" disabled={saving} aria-busy={saving}>
                {saving ? "Menyimpan…" : editing ? "Simpan Perubahan" : "Tambah Kendaraan"}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <AlertDialog
        open={Boolean(toDelete)}
        onOpenChange={(open) => {
          if (!open && !deleting) setToDelete(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Hapus {toDelete?.nomorPelat}?</AlertDialogTitle>
            <AlertDialogDescription>
              Kendaraan milik {toDelete?.namaPemilik} akan dihapus dari whitelist. Pembatalan
              tersedia melalui notifikasi setelah penghapusan berhasil.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleting}>Batal</AlertDialogCancel>
            <AlertDialogAction onClick={confirmDelete} disabled={deleting}>
              {deleting ? "Menghapus…" : "Hapus kendaraan"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </AppShell>
  );
}
