import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type User } from "@/lib/anpr/api";

export function LoginForm({
  sessionError,
  onLogin,
}: {
  /** Why the saved session could not be checked, if it could not. */
  sessionError: string;
  onLogin: (user: User) => void;
}) {
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const message = error || sessionError;
  return (
    <div className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-[5fr_7fr] lg:grid-rows-1">
      <div className="bg-[#242421] px-6 py-8 text-white lg:px-12 lg:py-12">
        <p className="font-display text-3xl uppercase tracking-[0.04em] lg:text-5xl">
          Gerbang OIKN
        </p>
        <div className="my-5 h-0.5 w-24 bg-brand" aria-hidden />
        <p className="max-w-sm font-semibold text-white/80">
          Kontrol akses kendaraan dengan pengenalan pelat nomor otomatis.
        </p>
      </div>
      <main className="flex items-start justify-center px-6 py-10 lg:items-center">
        <form
          className="grid w-full max-w-sm gap-5"
          onSubmit={async (e) => {
            e.preventDefault();
            setPending(true);
            setError("");
            const form = new FormData(e.currentTarget);
            try {
              await api.login(String(form.get("username")), String(form.get("password")));
              onLogin(await api.me());
            } catch (err) {
              setError(err instanceof Error ? err.message : "Gagal masuk. Coba lagi.");
              setPending(false);
            }
          }}
        >
          <h1 className="font-display text-2xl">Masuk ke akun Anda</h1>
          <div className="grid gap-2">
            <Label htmlFor="username">Nama pengguna</Label>
            <Input id="username" name="username" autoComplete="username" required />
          </div>
          <div className="grid gap-2">
            <Label htmlFor="password">Kata sandi</Label>
            <Input
              id="password"
              type="password"
              name="password"
              autoComplete="current-password"
              required
            />
          </div>
          {message && (
            <p
              role="alert"
              className="rounded-md border border-danger-border bg-danger-muted px-3 py-2 text-sm text-danger"
            >
              {message}
            </p>
          )}
          <Button type="submit" disabled={pending} className="h-12 text-base">
            {pending ? "Memproses…" : "Masuk"}
          </Button>
        </form>
      </main>
    </div>
  );
}
