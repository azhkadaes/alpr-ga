import { createFileRoute } from "@tanstack/react-router";
import { CheckCircle2, MinusCircle, Pencil, Plus, Search, ShieldCheck, Trash2, Users } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { AppShell } from "@/components/app-shell";
import { StatCard } from "@/components/anpr/indicators";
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
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useAnpr } from "@/lib/anpr/store";
import { isValidPlate, normalizePlate } from "@/lib/anpr/evaluate";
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

function WhitelistPage() {
  const {
    whitelist,
    addWhitelist,
    updateWhitelist,
    removeWhitelist,
    restoreWhitelist,
    toggleWhitelist,
    plateExists,
  } = useAnpr();

  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<WhitelistEntry | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [errors, setErrors] = useState<Partial<Record<keyof FormState, string>>>({});
  const [toDelete, setToDelete] = useState<WhitelistEntry | null>(null);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return whitelist.filter(
      (w) =>
        !q ||
        w.nomorPelat.toLowerCase().includes(q) ||
        w.namaPemilik.toLowerCase().includes(q),
    );
  }, [whitelist, search]);

  const stats = useMemo(
    () => ({
      total: whitelist.length,
      aktif: whitelist.filter((w) => w.status).length,
      nonaktif: whitelist.filter((w) => !w.status).length,
    }),
    [whitelist],
  );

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

  function validate(): boolean {
    const next: Partial<Record<keyof FormState, string>> = {};
    const plate = normalizePlate(form.nomorPelat);
    if (!plate) next.nomorPelat = "Nomor pelat wajib diisi.";
    else if (!isValidPlate(plate)) next.nomorPelat = "Format pelat tidak valid. Contoh: KT 1234 US";
    else if (plateExists(plate, editing?.id)) next.nomorPelat = "Nomor pelat sudah terdaftar.";

    if (!form.namaPemilik.trim()) next.namaPemilik = "Nama pemilik wajib diisi.";
    else if (form.namaPemilik.trim().length > 80) next.namaPemilik = "Maksimal 80 karakter.";
    if (form.catatan.length > 140) next.catatan = "Maksimal 140 karakter.";

    setErrors(next);
    return Object.keys(next).length === 0;
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validate()) return;
    const payload = {
      nomorPelat: normalizePlate(form.nomorPelat),
      namaPemilik: form.namaPemilik.trim(),
      catatan: form.catatan.trim() || undefined,
      status: form.status,
    };
    if (editing) {
      updateWhitelist(editing.id, payload);
      toast.success(`${payload.nomorPelat} diperbarui`);
    } else {
      addWhitelist(payload);
      toast.success(`${payload.nomorPelat} ditambahkan ke whitelist`);
    }
    setDialogOpen(false);
  }

  function confirmDelete() {
    if (!toDelete) return;
    const entry = toDelete;
    removeWhitelist(entry.id);
    setToDelete(null);
    toast.success(`${entry.nomorPelat} dihapus`, {
      action: { label: "Batalkan", onClick: () => restoreWhitelist(entry) },
    });
  }

  return (
    <AppShell
      title="Whitelist Kendaraan"
      subtitle="Kendaraan yang berhak melewati gerbang"
      actions={
        <Button onClick={openCreate} className="min-h-11 gap-2">
          <Plus className="size-4" aria-hidden />
          <span className="hidden sm:inline">Tambah Kendaraan</span>
        </Button>
      }
    >
      <div className="flex flex-col gap-4">
        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard label="Total kendaraan" value={stats.total} icon={<Users className="size-4" aria-hidden />} />
          <StatCard label="Status aktif" value={stats.aktif} tone="success" icon={<ShieldCheck className="size-4" aria-hidden />} />
          <StatCard label="Status nonaktif" value={stats.nonaktif} tone="warning" icon={<MinusCircle className="size-4" aria-hidden />} />
        </div>

        <div className="rounded-xl border bg-card">
          <div className="flex flex-wrap items-center gap-3 border-b px-4 py-3">
            <h2 className="text-sm font-semibold">Daftar Whitelist</h2>
            <div className="relative ml-auto w-full sm:w-64">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Cari pelat atau pemilik..."
                aria-label="Cari kendaraan"
                className="pl-9"
              />
            </div>
          </div>

          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-14">ID</TableHead>
                  <TableHead>Nomor Pelat</TableHead>
                  <TableHead>Nama Pemilik</TableHead>
                  <TableHead className="hidden lg:table-cell">Catatan</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead className="text-right">Aksi</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {filtered.map((entry) => (
                  <TableRow key={entry.id}>
                    <TableCell className="font-mono text-muted-foreground">#{entry.id}</TableCell>
                    <TableCell className="whitespace-nowrap font-mono font-semibold">{entry.nomorPelat}</TableCell>
                    <TableCell>{entry.namaPemilik}</TableCell>
                    <TableCell className="hidden max-w-56 truncate text-muted-foreground lg:table-cell">
                      {entry.catatan ?? "—"}
                    </TableCell>
                    <TableCell>
                      <button
                        type="button"
                        onClick={() => toggleWhitelist(entry.id)}
                        aria-pressed={entry.status}
                        aria-label={`Ubah status ${entry.nomorPelat}`}
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold transition-colors",
                          entry.status
                            ? "bg-success-muted text-success hover:bg-success-muted/70"
                            : "bg-muted text-muted-foreground hover:bg-muted/70",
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
                    <TableCell>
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
                  </TableRow>
                ))}
                {filtered.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={6} className="py-10 text-center text-sm text-muted-foreground">
                      {whitelist.length === 0
                        ? "Belum ada kendaraan terdaftar."
                        : "Tidak ada data yang sesuai dengan pencarian."}
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
        </div>
      </div>

      <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
        <DialogContent className="sm:max-w-md">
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
                  maxLength={12}
                  onChange={(e) => setForm({ ...form, nomorPelat: e.target.value.toUpperCase() })}
                  placeholder="KT 1234 US"
                  className="font-mono uppercase"
                  aria-invalid={Boolean(errors.nomorPelat)}
                  aria-describedby={errors.nomorPelat ? "err-pelat" : undefined}
                />
                {errors.nomorPelat && (
                  <p id="err-pelat" className="text-sm text-danger">{errors.nomorPelat}</p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="namaPemilik">Nama Pemilik</Label>
                <Input
                  id="namaPemilik"
                  value={form.namaPemilik}
                  maxLength={80}
                  onChange={(e) => setForm({ ...form, namaPemilik: e.target.value })}
                  placeholder="Budi Santoso"
                  aria-invalid={Boolean(errors.namaPemilik)}
                  aria-describedby={errors.namaPemilik ? "err-nama" : undefined}
                />
                {errors.namaPemilik && (
                  <p id="err-nama" className="text-sm text-danger">{errors.namaPemilik}</p>
                )}
              </div>

              <div className="flex flex-col gap-1.5">
                <Label htmlFor="catatan">Catatan (opsional)</Label>
                <Input
                  id="catatan"
                  value={form.catatan}
                  maxLength={140}
                  onChange={(e) => setForm({ ...form, catatan: e.target.value })}
                  placeholder="Kendaraan dinas"
                />
                {errors.catatan && <p className="text-sm text-danger">{errors.catatan}</p>}
              </div>

              <div className="flex items-center justify-between rounded-lg border bg-surface px-3 py-2.5">
                <div>
                  <Label htmlFor="status" className="cursor-pointer">Status aktif</Label>
                  <p className="text-xs text-muted-foreground">Nonaktif = akses ditolak di gerbang.</p>
                </div>
                <Switch
                  id="status"
                  checked={form.status}
                  onCheckedChange={(v) => setForm({ ...form, status: v })}
                />
              </div>
            </div>

            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogOpen(false)}>
                Batal
              </Button>
              <Button type="submit">{editing ? "Simpan Perubahan" : "Tambah"}</Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <AlertDialog open={Boolean(toDelete)} onOpenChange={(open) => !open && setToDelete(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Hapus {toDelete?.nomorPelat}?</AlertDialogTitle>
            <AlertDialogDescription>
              Kendaraan milik {toDelete?.namaPemilik} akan dihapus dari whitelist dan otomatis
              ditolak di gerbang. Tindakan ini bisa dibatalkan lewat notifikasi.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Batal</AlertDialogCancel>
            <AlertDialogAction onClick={confirmDelete}>Hapus</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </AppShell>
  );
}
