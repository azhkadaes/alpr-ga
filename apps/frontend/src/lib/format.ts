/** Deterministic formatting helpers (no locale surprises between SSR and client). */

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

const pad = (n: number) => String(n).padStart(2, "0");

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return `${pad(d.getDate())} ${MONTHS[d.getMonth()]} ${d.getFullYear()} · ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

export function formatTime(iso: string): string {
  const d = new Date(iso);
  return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

export function formatDateInput(iso: string): string {
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function relativeTime(iso: string, now: number): string {
  const diff = Math.max(0, now - new Date(iso).getTime());
  const mins = Math.floor(diff / 60_000);
  if (mins < 1) return "baru saja";
  if (mins < 60) return `${mins} menit lalu`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} jam lalu`;
  return `${Math.floor(hours / 24)} hari lalu`;
}

/** Which rows of a paged list are on screen: "1–10 dari 75 kendaraan". */
export function rowRange(page: number, pageSize: number, total: number, noun: string): string {
  if (!total) return `0 ${noun}`;
  const first = (page - 1) * pageSize + 1;
  return `${first}–${Math.min(page * pageSize, total)} dari ${total} ${noun}`;
}

export function percent(value: number): string {
  // Rounded down, so a confidence just below the OCR threshold never shows as the threshold itself;
  // the epsilon keeps binary fractions such as 0.29 * 100 = 28.999... at their intended percentage.
  return `${Math.floor(value * 100 + 1e-9)}%`;
}

/** success | warning | danger token name for a 0..1 confidence value. */
export function confidenceTone(value: number): "success" | "warning" | "danger" {
  if (value >= 0.85) return "success";
  if (value >= 0.7) return "warning";
  return "danger";
}
