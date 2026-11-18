import { Link, useRouterState } from "@tanstack/react-router";
import {
  Activity,
  CarFront,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  ScrollText,
  ShieldCheck,
  Sun,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { useTheme } from "@/lib/theme";
import { formatDateTime } from "@/lib/format";
import { useAnpr } from "@/lib/anpr/store";
import { cn } from "@/lib/utils";

interface NavItem {
  title: string;
  url: "/" | "/access-log" | "/whitelist";
  icon: LucideIcon;
}

const NAV: NavItem[] = [
  { title: "Monitor Perlintasan", url: "/", icon: Activity },
  { title: "Log Akses", url: "/access-log", icon: ScrollText },
  { title: "Whitelist Kendaraan", url: "/whitelist", icon: ShieldCheck },
];

function Navigation({
  close,
  collapsed = false,
  onToggleCollapse,
}: {
  close?: () => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}) {
  const { user, logout } = useAnpr();
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  return (
    <>
      <div
        data-sidebar="header"
        className={cn(
          "flex min-h-16 items-center border-b p-3",
          collapsed ? "flex-col justify-center gap-2" : "gap-3",
        )}
      >
        <div className="grid size-9 shrink-0 place-items-center rounded-lg bg-primary text-primary-foreground">
          <CarFront className="size-5" aria-hidden />
        </div>
        {!collapsed && (
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold">Gerbang OIKN</p>
            <p className="text-xs text-muted-foreground">Sistem Akses Kendaraan</p>
          </div>
        )}
        {onToggleCollapse && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Perluas sidebar" : "Ciutkan sidebar"}
            aria-expanded={!collapsed}
            aria-keyshortcuts="Control+B Meta+B"
            title={collapsed ? "Perluas sidebar (Ctrl+B)" : "Ciutkan sidebar (Ctrl+B)"}
          >
            {collapsed ? (
              <PanelLeftOpen className="size-4" aria-hidden />
            ) : (
              <PanelLeftClose className="size-4" aria-hidden />
            )}
          </Button>
        )}
      </div>
      <nav
        data-sidebar="content"
        className="flex-1 overflow-y-auto px-2 py-3"
        aria-label="Navigasi utama"
      >
        {!collapsed && (
          <p
            data-sidebar="group-label"
            className="mb-1 px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground"
          >
            Navigasi
          </p>
        )}
        <ul data-sidebar="menu" className="space-y-1">
          {NAV.map((item) => {
            const active = pathname === item.url;
            return (
              <li key={item.url}>
                <Link
                  to={item.url}
                  onClick={close}
                  aria-current={active ? "page" : undefined}
                  aria-label={collapsed ? item.title : undefined}
                  title={collapsed ? item.title : undefined}
                  data-sidebar="menu-button"
                  data-active={active}
                  className={cn(
                    "relative flex min-h-10 items-center rounded-lg text-sm font-medium transition-colors motion-reduce:transition-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset",
                    collapsed ? "justify-center px-0" : "gap-3 px-3",
                    active
                      ? "bg-sidebar-accent text-sidebar-accent-foreground before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-sidebar-primary"
                      : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-foreground",
                  )}
                >
                  <item.icon className="size-4 shrink-0" aria-hidden />
                  {!collapsed && <span className="truncate">{item.title}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div
        data-sidebar="footer"
        className={cn(
          "border-t",
          collapsed ? "flex flex-col items-center gap-2 p-2" : "flex items-center gap-2 p-3",
        )}
      >
        <div
          className={cn(
            "flex min-w-0 items-center",
            collapsed ? "justify-center" : "flex-1 gap-2.5",
          )}
        >
          <span
            className="grid size-9 shrink-0 place-items-center rounded-full bg-accent text-sm font-semibold text-accent-foreground"
            aria-hidden="true"
          >
            {user.username.slice(0, 1).toUpperCase()}
          </span>
          {!collapsed && (
            <div className="min-w-0">
              <p className="text-[11px] text-muted-foreground">
                {user.role === "admin" ? "Admin" : "Petugas Keamanan"}
              </p>
              <p className="truncate text-sm font-medium">{user.username}</p>
            </div>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => void logout()}
          aria-label="Keluar"
          title="Keluar"
        >
          <LogOut className="size-4" aria-hidden />
        </Button>
      </div>
    </>
  );
}

function Clock() {
  const [now, setNow] = useState<string | null>(null);
  useEffect(() => {
    const tick = () => setNow(formatDateTime(new Date().toISOString()));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <span className="hidden font-mono text-xs text-muted-foreground lg:inline">{now ?? "—"}</span>
  );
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
      {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
    </Button>
  );
}

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const { online } = useAnpr();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  useEffect(() => {
    function handleSidebarShortcut(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "b") {
        event.preventDefault();
        if (window.matchMedia("(max-width: 767px)").matches) {
          setMobileOpen((open) => !open);
        } else {
          setSidebarCollapsed((collapsed) => !collapsed);
        }
      }
    }

    document.addEventListener("keydown", handleSidebarShortcut);
    return () => document.removeEventListener("keydown", handleSidebarShortcut);
  }, []);

  return (
    <div className="flex min-h-dvh bg-background">
      <aside
        data-sidebar="sidebar"
        data-state={sidebarCollapsed ? "collapsed" : "expanded"}
        data-collapsible={sidebarCollapsed ? "icon" : undefined}
        aria-label="Sidebar navigasi"
        className={cn(
          "group/sidebar sticky top-0 hidden h-dvh shrink-0 self-start flex-col overflow-hidden border-r bg-sidebar text-sidebar-foreground transition-[width] duration-200 ease-linear motion-reduce:transition-none md:flex",
          sidebarCollapsed ? "w-14" : "w-56",
        )}
      >
        <Navigation
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((value) => !value)}
        />
      </aside>
      <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
        <SheetContent
          side="left"
          className="flex h-full w-72 flex-col gap-0 border-r bg-sidebar p-0 text-sidebar-foreground sm:max-w-sm"
        >
          <SheetTitle className="sr-only">Navigasi Gerbang OIKN</SheetTitle>
          <Navigation close={() => setMobileOpen(false)} />
        </SheetContent>
      </Sheet>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-20 flex flex-wrap items-center gap-3 border-b bg-sidebar/95 px-3 py-3 backdrop-blur sm:px-5">
          <Button
            className="md:hidden"
            variant="ghost"
            size="icon"
            onClick={() => setMobileOpen(true)}
            aria-label="Buka navigasi"
            aria-expanded={mobileOpen}
            aria-haspopup="dialog"
            title="Buka navigasi"
          >
            <Menu className="size-5" />
          </Button>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-base font-semibold sm:text-lg">{title}</h1>
            {subtitle && <p className="truncate text-xs text-muted-foreground">{subtitle}</p>}
          </div>
          <div className="flex items-center gap-2">
            <span
              className={cn(
                "hidden rounded-full px-2.5 py-1 text-xs font-medium sm:inline",
                online ? "bg-success-muted text-success" : "bg-danger-muted text-danger",
              )}
            >
              API {online ? "terhubung" : "terputus"}
            </span>
            <Clock />
            {actions}
            <ThemeToggle />
          </div>
        </header>
        <main className="p-3 sm:p-5">{children}</main>
      </div>
    </div>
  );
}
