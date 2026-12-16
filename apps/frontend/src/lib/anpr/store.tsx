import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { LoginForm } from "../../components/login-form";
import { api, ApiError, type User, type DailyStats, type DeviceHealth } from "./api";
import { plateKey } from "./plate";
import type { Passage, WhitelistEntry } from "./types";
import { toast } from "sonner";

interface StoreValue {
  user: User;
  hydrated: boolean;
  online: boolean;
  /** Newest first; the first one is the current passage. */
  recentPassages: Passage[];
  whitelist: WhitelistEntry[];
  stats: DailyStats | null;
  health: DeviceHealth[];
  recognitionFailures: Passage[];
  /** Changes whenever a passage closes, so pages can reload what depends on it. */
  revision: number;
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
  const [recentPassages, setRecentPassages] = useState<Passage[]>([]);
  const [whitelist, setWhitelist] = useState<WhitelistEntry[]>([]);
  const [stats, setStats] = useState<DailyStats | null>(null);
  const [health, setHealth] = useState<DeviceHealth[]>([]);
  const [recognitionFailures, setRecognitionFailures] = useState<Passage[]>([]);
  const [revision, setRevision] = useState(0);
  const [sectionErrors, setSectionErrors] = useState<Record<string, string>>({});
  const [monitorError, setMonitorError] = useState("");
  const generation = useRef(0);
  const monitorRequest = useRef<AbortController | null>(null);
  const secondaryRequest = useRef<AbortController | null>(null);
  const whitelistRequest = useRef<AbortController | null>(null);
  const closedPassages = useRef("");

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
    closedPassages.current = "";
    setUser(null);
    setRecentPassages([]);
    setStats(null);
    setWhitelist([]);
    setHealth([]);
    setRecognitionFailures([]);
    setHydrated(false);
    setOnline(false);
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
      // A fresh poll also lets the visible passages retry a failed display report, even if no data changed.
      setRecentPassages(data.recentPassages);
      replaceChanged(setHealth, data.devices);
      // Closed passages are the access log's rows, so a new one means the log has changed.
      const closed = data.recentPassages
        .filter((passage) => passage.status !== "processing")
        .map((passage) => passage.id)
        .join();
      if (closedPassages.current !== closed) {
        closedPassages.current = closed;
        setRevision((v) => v + 1);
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
          "stats",
          () => api.dailyStats(undefined, request.signal),
          (value: unknown) => replaceChanged(setStats, value as DailyStats),
        ],
        [
          "recognitionFailures",
          () => api.recognitionFailures(request.signal),
          (value: unknown) => replaceChanged(setRecognitionFailures, value as Passage[]),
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
      toast.error(e instanceof Error ? e.message : "Permintaan gagal.");
      throw e;
    }
  }
  if (!checked)
    return (
      <main className="p-8" role="status">
        Memuat sesi...
      </main>
    );
  if (!user) return <LoginForm sessionError={error} onLogin={setUser} />;
  const value: StoreValue = {
    user,
    hydrated,
    online,
    recentPassages,
    whitelist,
    stats,
    health,
    recognitionFailures,
    revision,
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
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-danger-border bg-danger-muted px-4 py-1 text-sm text-danger sm:px-6"
        >
          <span>{monitorError}. Data terakhir mungkin kedaluwarsa.</span>
          <button
            type="button"
            className="min-h-10 cursor-pointer font-semibold underline underline-offset-4"
            onClick={() => void refreshMonitor()}
          >
            Coba lagi
          </button>
        </div>
      )}
      {Object.entries(sectionErrors).map(([name, message]) => (
        <div
          key={name}
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-warning-border bg-warning-muted px-4 py-1 text-sm text-warning sm:px-6"
        >
          <span>
            {
              (
                {
                  stats: "Statistik",
                  recognitionFailures: "Daftar verifikasi",
                  whitelist: "Whitelist",
                } as Record<string, string>
              )[name]
            }
            : {message} Data terakhir tetap ditampilkan.
          </span>
          <button
            type="button"
            className="min-h-10 cursor-pointer font-semibold underline underline-offset-4"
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
