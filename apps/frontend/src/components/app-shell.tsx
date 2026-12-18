import { Link, useRouterState } from "@tanstack/react-router";
import { LogOut, Moon, Sun } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { useTheme } from "@/lib/theme";
import { formatTime } from "@/lib/format";
import { runtimeLabel } from "@/lib/anpr/monitor-labels";
import { useAnpr } from "@/lib/anpr/store";
import { cn } from "@/lib/utils";

const NAV = [
  { title: "Monitor", url: "/" },
  { title: "Log Akses", url: "/access-log" },
  { title: "Whitelist", url: "/whitelist" },
] as const;

function Navigation() {
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  return (
    <nav
      aria-label="Navigasi utama"
      className="order-last -mx-4 w-[calc(100%+2rem)] border-t px-2 md:order-none md:mx-0 md:w-auto md:border-0 md:px-0"
    >
      <ul className="flex">
        {NAV.map((item) => {
          const active = pathname === item.url;
          return (
            <li key={item.url}>
              <Link
                to={item.url}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-12 items-center border-b-[3px] px-3 pt-[3px] text-sm font-semibold transition-colors focus-visible:-outline-offset-2 md:h-16",
                  active
                    ? "border-brand text-link"
                    : "border-transparent text-muted-foreground hover:text-foreground",
                )}
              >
                {item.title}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Whether the dashboard is receiving data and the worker can read plates, on every page. */
function SystemStatus() {
  const { hydrated, online, health } = useAnpr();
  const workers = health.filter((device) => device.kind === "inference_worker");
  const isReady = (device: (typeof workers)[number]) =>
    device.status === "online" && device.runtime?.state === "ready";
  // With several workers, one that needs attention matters more than one that is ready.
  const worker = workers.find((device) => !isReady(device)) ?? workers[0];

  let label = "Worker belum terhubung";
  let dot = "bg-warning";
  if (!online) {
    label = hydrated ? "Koneksi terputus" : "Menghubungkan…";
    dot = hydrated ? "bg-danger" : "bg-muted-foreground";
  } else if (worker) {
    label = runtimeLabel(worker);
    if (isReady(worker)) dot = "bg-success";
  }
  return (
    <p role="status" className="flex min-w-0 items-center gap-2 text-sm">
      <span className={cn("size-2 shrink-0 rounded-full", dot)} aria-hidden />
      <span className="truncate" title={label}>
        {label}
      </span>
    </p>
  );
}

function Clock() {
  const [now, setNow] = useState<string | null>(null);
  useEffect(() => {
    const tick = () => setNow(formatTime(new Date().toISOString()));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);
  return <span className="tabular hidden text-sm text-muted-foreground lg:inline">{now}</span>;
}

function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <Button
      variant="ghost"
      size="icon"
      onClick={toggle}
      aria-label={theme === "dark" ? "Aktifkan mode terang" : "Aktifkan mode gelap"}
      title={theme === "dark" ? "Mode terang" : "Mode gelap"}
    >
      {theme === "dark" ? <Sun aria-hidden /> : <Moon aria-hidden />}
    </Button>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAnpr();
  return (
    <div className="min-h-dvh bg-background">
      <header className="sticky top-0 z-20 border-b bg-card">
        <div className="mx-auto flex max-w-[100rem] flex-wrap items-center gap-x-3 px-4 sm:gap-x-6 sm:px-6">
          <Link
            to="/"
            className="flex h-16 shrink-0 items-center font-display text-lg font-semibold tracking-tight sm:text-xl"
          >
            Gerbang OIKN
          </Link>
          <Navigation />
          <div className="ml-auto flex min-w-0 flex-1 items-center justify-end gap-2 sm:gap-3">
            <SystemStatus />
            <Clock />
            <span className="hidden max-w-40 truncate border-l pl-3 text-sm lg:inline">
              {user.username}
              <span className="text-muted-foreground">
                {" "}
                · {user.role === "admin" ? "Admin" : "Petugas Keamanan"}
              </span>
            </span>
            <div className="flex shrink-0">
              <ThemeToggle />
              <Button
                variant="ghost"
                size="icon"
                onClick={() => void logout()}
                aria-label="Keluar"
                title={`Keluar (${user.username})`}
              >
                <LogOut aria-hidden />
              </Button>
            </div>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[100rem] px-4 py-5 sm:px-6">{children}</main>
    </div>
  );
}

export function PageHeader({
  title,
  summary,
  actions,
}: {
  title: string;
  summary: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="font-display text-3xl font-semibold leading-tight tracking-tight">
          {title}
        </h1>
        <p className="mt-1 text-muted-foreground">{summary}</p>
      </div>
      {actions}
    </div>
  );
}
