import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  api,
  ApiError,
  type User,
  type DailyStats,
  type DeviceHealth,
  type GateCommand,
} from "./api";
import { plateKey } from "./plate";
import type { DecidedPassage, Passage, WhitelistEntry } from "./types";
import { toast } from "sonner";

interface StoreValue {
  user: User;
  hydrated: boolean;
  online: boolean;
  currentPassage: Passage | null;
  lastDecidedPassage: DecidedPassage | null;
  /** The newest passages of the access log, for the monitor's recent activity. */
  accessLog: Passage[];
  whitelist: WhitelistEntry[];
  stats: DailyStats | null;
  health: DeviceHealth[];
  recognitionFailures: Passage[];
  gateCommands: GateCommand[];
  /** Changes whenever a new access decision arrives, so pages can reload what depends on it. */
  revision: number;
  monitorUpdatedAt: string | null;
  sectionErrors: Record<string, string>;
  retrySections: () => Promise<void>;
  logout: () => Promise<void>;
  addWhitelist: (data: Omit<WhitelistEntry, "id">) => Promise<WhitelistEntry>;
  updateWhitelist: (
    id: number,
    data: Partial<Omit<WhitelistEntry, "id">>,
  ) => Promise<WhitelistEntry>;
  removeWhitelist: (id: number) => Promise<void>;
  restoreWhitelist: (entry: WhitelistEntry) => Promise<WhitelistEntry>;
  toggleWhitelist: (id: number) => Promise<WhitelistEntry>;
  plateExists: (plate: string, exceptId?: number) => boolean;
}
const StoreContext = createContext<StoreValue | null>(null);

export function AnprProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState("");
  const [hydrated, setHydrated] = useState(false);
  const [online, setOnline] = useState(false);
  const [lastDecidedPassage, setLastDecidedPassage] = useState<DecidedPassage | null>(null);
  const [accessLog, setAccessLog] = useState<Passage[]>([]);
  const [whitelist, setWhitelist] = useState<WhitelistEntry[]>([]);
  const [stats, setStats] = useState<DailyStats | null>(null);
  const [health, setHealth] = useState<DeviceHealth[]>([]);
  const [recognitionFailures, setRecognitionFailures] = useState<Passage[]>([]);
  const [gateCommands, setGateCommands] = useState<GateCommand[]>([]);
  const [revision, setRevision] = useState(0);
  const [pending, setPending] = useState(false);
  const [currentPassage, setCurrentPassage] = useState<Passage | null>(null);
  const [monitorUpdatedAt, setMonitorUpdatedAt] = useState<string | null>(null);
  const [sectionErrors, setSectionErrors] = useState<Record<string, string>>({});
  const [monitorError, setMonitorError] = useState("");
  const generation = useRef(0);
  const monitorRequest = useRef<AbortController | null>(null);
  const secondaryRequest = useRef<AbortController | null>(null);
  const whitelistRequest = useRef<AbortController | null>(null);
  const lastDecidedId = useRef<number | null>(null);
  const timestampUpdated = useRef(0);

  function replaceChanged<T>(setter: (action: (previous: T) => T) => void, value: T) {
    setter((previous) => (JSON.stringify(previous) === JSON.stringify(value) ? previous : value));
  }
  const abortReads = useCallback(() => {
    for (const request of [monitorRequest, secondaryRequest, whitelistRequest]) {
      request.current?.abort();
      request.current = null;
    }
  }, []);
  const invalidateReads = useCallback(() => {
    generation.current++;
    abortReads();
  }, [abortReads]);
  const clearSession = useCallback(() => {
    generation.current++;
    abortReads();
    lastDecidedId.current = null;
    setUser(null);
    setLastDecidedPassage(null);
    setCurrentPassage(null);
    setAccessLog([]);
    setStats(null);
    setWhitelist([]);
    setHealth([]);
    setRecognitionFailures([]);
    setGateCommands([]);
    setHydrated(false);
    setOnline(false);
    setMonitorUpdatedAt(null);
    setSectionErrors({});
    setMonitorError("");
  }, [abortReads]);
  useEffect(() => {
    const request = new AbortController();
    api
      .me(request.signal)
      .then((value) => {
        if (!request.signal.aborted) setUser(value);
      })
      .catch((e) => {
        if (!request.signal.aborted && !(e instanceof ApiError && e.status === 401))
          setError(e.message);
      })
      .finally(() => {
        if (!request.signal.aborted) setChecked(true);
      });
    return () => request.abort();
  }, []);

  const refreshMonitor = useCallback(async () => {
    if (monitorRequest.current) return;
    const request = new AbortController();
    const epoch = generation.current;
    monitorRequest.current = request;
    try {
      const data = await api.monitor(request.signal);
      if (request.signal.aborted || epoch !== generation.current) return;
      replaceChanged(setLastDecidedPassage, data.lastDecidedPassage);
      replaceChanged(setCurrentPassage, data.currentPassage);
      replaceChanged(setHealth, data.devices);
      if (lastDecidedId.current !== (data.lastDecidedPassage?.id ?? null)) {
        lastDecidedId.current = data.lastDecidedPassage?.id ?? null;
        setRevision((v) => v + 1);
      }
      if (Date.now() - timestampUpdated.current >= 5000) {
        timestampUpdated.current = Date.now();
        setMonitorUpdatedAt(data.checkedAt);
      }
      setHydrated(true);
      setOnline(true);
      setMonitorError("");
    } catch (e) {
      if (request.signal.aborted || epoch !== generation.current) return;
      if (e instanceof ApiError && e.status === 401) clearSession();
      else {
        setOnline(false);
        setMonitorError(e instanceof Error ? e.message : "Monitor tidak dapat diperbarui");
      }
    } finally {
      if (monitorRequest.current === request) monitorRequest.current = null;
    }
  }, [clearSession]);

  const refreshSecondary = useCallback(async () => {
    if (secondaryRequest.current) return;
    const request = new AbortController();
    const epoch = generation.current;
    secondaryRequest.current = request;
    try {
      const resources = [
        [
          "accessLog",
          () => api.accessLog({ pageSize: 6 }, request.signal),
          (value: unknown) => replaceChanged(setAccessLog, (value as { items: Passage[] }).items),
        ],
        [
          "stats",
          () => api.dailyStats(undefined, request.signal),
          (value: unknown) => replaceChanged(setStats, value as DailyStats),
        ],
        [
          "recognitionFailures",
          () => api.recognitionFailures(request.signal),
          (value: unknown) => replaceChanged(setRecognitionFailures, value as Passage[]),
        ],
        [
          "gateCommands",
          () => api.gateCommands(request.signal),
          (value: unknown) => replaceChanged(setGateCommands, value as GateCommand[]),
        ],
      ] as const;
      const results = await Promise.allSettled(resources.map(([, read]) => read()));
      if (request.signal.aborted || epoch !== generation.current) return;
      results.forEach((result, index) => {
        if (epoch !== generation.current) return;
        const [name, , update] = resources[index]!;
        if (result.status === "fulfilled") {
          update(result.value);
          setSectionErrors((previous) => {
            if (!(name in previous)) return previous;
            const next = { ...previous };
            delete next[name];
            return next;
          });
        } else if (result.reason instanceof ApiError && result.reason.status === 401)
          clearSession();
        else
          setSectionErrors((previous) => ({
            ...previous,
            [name]: "Bagian ini belum dapat diperbarui.",
          }));
      });
    } finally {
      if (secondaryRequest.current === request) secondaryRequest.current = null;
    }
  }, [clearSession]);

  const refreshWhitelist = useCallback(async () => {
    if (whitelistRequest.current) return;
    const request = new AbortController();
    const epoch = generation.current;
    whitelistRequest.current = request;
    try {
      const entries: WhitelistEntry[] = [];
      for (let page = 1; ; page++) {
        const result = await api.listWhitelist({ page, pageSize: 100 }, request.signal);
        if (request.signal.aborted || epoch !== generation.current) return;
        entries.push(...result.items);
        if (entries.length >= result.total || !result.items.length) break;
      }
      replaceChanged(setWhitelist, entries);
      setSectionErrors((previous) => {
        const next = { ...previous };
        delete next["whitelist"];
        return next;
      });
    } catch (e) {
      if (request.signal.aborted || epoch !== generation.current) return;
      if (e instanceof ApiError && e.status === 401) clearSession();
      else
        setSectionErrors((previous) => ({
          ...previous,
          whitelist: "Whitelist belum dapat diperbarui.",
        }));
      throw e;
    } finally {
      if (whitelistRequest.current === request) whitelistRequest.current = null;
    }
  }, [clearSession]);

  useEffect(() => {
    if (!user) return;
    generation.current++;
    let secondaryAt = 0;
    let whitelistAt = 0;
    const refresh = () => {
      if (document.visibilityState === "hidden") {
        abortReads();
        return;
      }
      void refreshMonitor();
      if (Date.now() - secondaryAt >= 5000) {
        secondaryAt = Date.now();
        void refreshSecondary();
      }
      if (Date.now() - whitelistAt >= 30000) {
        whitelistAt = Date.now();
        void refreshWhitelist().catch(() => {});
      }
    };
    refresh();
    const poll = setInterval(refresh, 500);
    const resume = () => {
      secondaryAt = 0;
      whitelistAt = 0;
      refresh();
    };
    document.addEventListener("visibilitychange", resume);
    return () => {
      invalidateReads();
      clearInterval(poll);
      document.removeEventListener("visibilitychange", resume);
      abortReads();
    };
  }, [user, refreshMonitor, refreshSecondary, refreshWhitelist, abortReads, invalidateReads]);

  async function mutate<T>(
    action: () => Promise<T>,
    refreshAfter: () => Promise<void>,
  ): Promise<T> {
    const epoch = generation.current;
    try {
      const saved = await action();
      if (epoch === generation.current) {
        abortReads();
        await refreshAfter();
      }
      return saved;
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Request failed");
      throw e;
    }
  }
  if (!checked)
    return (
      <main className="p-8" role="status">
        Memuat sesi...
      </main>
    );
  if (!user)
    return (
      <main className="flex min-h-dvh items-center justify-center p-6">
        <form
          className="grid w-full max-w-sm gap-4 rounded-xl border bg-card p-6"
          onSubmit={async (e) => {
            e.preventDefault();
            setPending(true);
            setError("");
            const form = new FormData(e.currentTarget);
            try {
              await api.login(String(form.get("username")), String(form.get("password")));
              setUser(await api.me());
            } catch (err) {
              setError(err instanceof Error ? err.message : "Login failed");
            } finally {
              setPending(false);
            }
          }}
        >
          <h1 className="text-xl font-semibold">Masuk - Gerbang OIKN</h1>
          <label>
            Nama pengguna
            <input
              className="mt-1 w-full rounded border bg-background p-2"
              name="username"
              autoComplete="username"
              required
            />
          </label>
          <label>
            Kata sandi
            <input
              className="mt-1 w-full rounded border bg-background p-2"
              type="password"
              name="password"
              autoComplete="current-password"
              required
            />
          </label>
          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
          <button disabled={pending} className="rounded bg-primary p-2 text-primary-foreground">
            {pending ? "Memproses..." : "Masuk"}
          </button>
        </form>
      </main>
    );
  const value: StoreValue = {
    user,
    hydrated,
    online,
    currentPassage,
    lastDecidedPassage,
    accessLog,
    whitelist,
    stats,
    health,
    recognitionFailures,
    gateCommands,
    revision,
    monitorUpdatedAt,
    sectionErrors,
    retrySections: async () => {
      await Promise.allSettled([refreshSecondary(), refreshWhitelist()]);
    },
    logout: async () => {
      await api.logout();
      clearSession();
    },
    addWhitelist: (data) => mutate(() => api.createWhitelist(data), refreshWhitelist),
    updateWhitelist: (id, data) => mutate(() => api.updateWhitelist(id, data), refreshWhitelist),
    removeWhitelist: (id) => mutate(() => api.deleteWhitelist(id), refreshWhitelist),
    restoreWhitelist: (entry) => mutate(() => api.restoreWhitelist(entry), refreshWhitelist),
    toggleWhitelist: (id) =>
      mutate(
        () => api.updateWhitelist(id, { status: !whitelist.find((w) => w.id === id)?.status }),
        refreshWhitelist,
      ),
    plateExists: (plate, exceptId) =>
      whitelist.some((w) => w.id !== exceptId && plateKey(w.nomorPelat) === plateKey(plate)),
  };
  return (
    <StoreContext.Provider value={value}>
      {monitorError && (
        <div role="alert" className="bg-destructive/10 p-3">
          {monitorError} - Data terakhir mungkin kedaluwarsa.{" "}
          <button onClick={() => void refreshMonitor()}>Coba lagi</button>
        </div>
      )}
      {Object.entries(sectionErrors).map(([name, message]) => (
        <div
          key={name}
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 border-b bg-warning-muted px-4 py-2 text-sm"
        >
          <span>
            {
              (
                {
                  accessLog: "Aktivitas",
                  stats: "Statistik",
                  recognitionFailures: "Daftar verifikasi",
                  gateCommands: "Status gerbang",
                  whitelist: "Whitelist",
                } as Record<string, string>
              )[name]
            }
            : {message} Data terakhir tetap ditampilkan.
          </span>
          <button
            type="button"
            className="min-h-11 underline underline-offset-4"
            onClick={() => void value.retrySections()}
          >
            Coba lagi
          </button>
        </div>
      ))}
      {children}
    </StoreContext.Provider>
  );
}
export function useAnpr(): StoreValue {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useAnpr must be used inside AnprProvider");
  return ctx;
}
