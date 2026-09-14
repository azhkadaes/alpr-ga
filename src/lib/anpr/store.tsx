import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { evaluateInference, normalizePlate } from "./evaluate";
import { SIMULATOR_PLATES, SEED_WHITELIST, SNAPSHOTS, buildSeed } from "./seed";
import type { AccessLog, InferenceEvent, InferenceEventInput, WhitelistEntry } from "./types";

/**
 * Frontend-only store. The interface below (listWhitelist / pushEvent /
 * appendLog) is the seam for a future backend: swap the localStorage backing
 * for database calls and no UI component changes.
 */

const STORAGE_KEY = "gerbang-oikn:v1";
const MAX_EVENTS = 60;
const MAX_LOGS = 400;

interface Persisted {
  whitelist: WhitelistEntry[];
  events: InferenceEvent[];
  logs: AccessLog[];
}

interface StoreValue extends Persisted {
  hydrated: boolean;
  latestEvent: InferenceEvent | null;
  /** Push an inference event through the decision pipeline. Returns the log. */
  pushEvent: (input: InferenceEventInput) => AccessLog;
  /** Generate + push a synthetic event (demo / smoke test). */
  simulateScan: (plate?: string) => AccessLog;
  /** Guard grants a one-time access for a rejected log. Returns the updated log. */
  overrideLog: (logId: number) => AccessLog | null;
  addWhitelist: (data: Omit<WhitelistEntry, "id">) => void;
  updateWhitelist: (id: number, data: Omit<WhitelistEntry, "id">) => void;
  removeWhitelist: (id: number) => void;
  restoreWhitelist: (entry: WhitelistEntry) => void;
  toggleWhitelist: (id: number) => void;
  plateExists: (plate: string, exceptId?: number) => boolean;
  resetDemo: () => void;
}

const StoreContext = createContext<StoreValue | null>(null);

function load(): Persisted | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Persisted;
    if (!Array.isArray(parsed.whitelist) || !Array.isArray(parsed.logs)) return null;
    return parsed;
  } catch {
    return null;
  }
}

function freshState(): Persisted {
  const { events, logs } = buildSeed(new Date());
  return { whitelist: SEED_WHITELIST, events, logs };
}

export function AnprProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<Persisted>({ whitelist: SEED_WHITELIST, events: [], logs: [] });
  const [hydrated, setHydrated] = useState(false);
  const stateRef = useRef(state);
  stateRef.current = state;

  // Hydrate on the client only, so SSR markup stays deterministic.
  useEffect(() => {
    setState(load() ?? freshState());
    setHydrated(true);
  }, []);

  useEffect(() => {
    if (!hydrated) return;
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch {
      /* quota / private mode — non-fatal */
    }
  }, [state, hydrated]);

  const pushEvent = useCallback((input: InferenceEventInput): AccessLog => {
    const current = stateRef.current;
    const nextEventId = Math.max(300, ...current.events.map((e) => e.id)) + 1;
    const event: InferenceEvent = { id: nextEventId, ...input, plate: normalizePlate(input.plate) };
    const nextLogId = current.logs.reduce((m, l) => Math.max(m, l.id), 0) + 1;
    const log: AccessLog = { id: nextLogId, ...evaluateInference(event, current.whitelist).log };

    setState((prev) => ({
      ...prev,
      events: [event, ...prev.events].slice(0, MAX_EVENTS),
      logs: [log, ...prev.logs].slice(0, MAX_LOGS),
    }));
    return log;
  }, []);

  const simulateScan = useCallback(
    (plate?: string): AccessLog => {
      const pick = plate ?? SIMULATOR_PLATES[Math.floor(Math.random() * SIMULATOR_PLATES.length)]!;
      const registered = stateRef.current.whitelist.some(
        (w) => normalizePlate(w.nomorPelat) === normalizePlate(pick),
      );
      // Unregistered plates skew toward lower OCR confidence, like real hardware.
      const ocr = registered
        ? 0.86 + Math.random() * 0.13
        : 0.55 + Math.random() * 0.4;
      return pushEvent({
        plate: pick,
        confidenceOcr: Number(ocr.toFixed(2)),
        confidenceDetection: Number((Math.min(0.99, ocr + 0.03 + Math.random() * 0.06)).toFixed(2)),
        timestamp: new Date().toISOString(),
        cameraId: "CAM-01",
        snapshotUrl: SNAPSHOTS[Math.floor(Math.random() * SNAPSHOTS.length)]!,
        responseMs: Math.round(180 + Math.random() * 320),
      });
    },
    [pushEvent],
  );

  const overrideLog = useCallback((logId: number): AccessLog | null => {
    const existing = stateRef.current.logs.find((l) => l.id === logId);
    if (!existing || existing.overridden || existing.decision === "Diterima") return null;
    const updated: AccessLog = {
      ...existing,
      decision: "Diterima",
      reason: "GUARD_OVERRIDE",
      overridden: true,
      overriddenAt: new Date().toISOString(),
      originalDecision: existing.decision,
      originalReason: existing.reason,
    };
    setState((prev) => ({
      ...prev,
      logs: prev.logs.map((l) => (l.id === logId ? updated : l)),
    }));
    return updated;
  }, []);

  const addWhitelist: StoreValue["addWhitelist"] = useCallback((data) => {
    setState((prev) => ({
      ...prev,
      whitelist: [
        ...prev.whitelist,
        { id: prev.whitelist.reduce((m, w) => Math.max(m, w.id), 0) + 1, ...data, nomorPelat: normalizePlate(data.nomorPelat) },
      ],
    }));
  }, []);

  const updateWhitelist: StoreValue["updateWhitelist"] = useCallback((id, data) => {
    setState((prev) => ({
      ...prev,
      whitelist: prev.whitelist.map((w) =>
        w.id === id ? { id, ...data, nomorPelat: normalizePlate(data.nomorPelat) } : w,
      ),
    }));
  }, []);

  const removeWhitelist: StoreValue["removeWhitelist"] = useCallback((id) => {
    setState((prev) => ({ ...prev, whitelist: prev.whitelist.filter((w) => w.id !== id) }));
  }, []);

  const restoreWhitelist: StoreValue["restoreWhitelist"] = useCallback((entry) => {
    setState((prev) =>
      prev.whitelist.some((w) => w.id === entry.id)
        ? prev
        : { ...prev, whitelist: [...prev.whitelist, entry].sort((a, b) => a.id - b.id) },
    );
  }, []);

  const toggleWhitelist: StoreValue["toggleWhitelist"] = useCallback((id) => {
    setState((prev) => ({
      ...prev,
      whitelist: prev.whitelist.map((w) => (w.id === id ? { ...w, status: !w.status } : w)),
    }));
  }, []);

  const plateExists: StoreValue["plateExists"] = useCallback((plate, exceptId) => {
    const target = normalizePlate(plate);
    return stateRef.current.whitelist.some(
      (w) => normalizePlate(w.nomorPelat) === target && w.id !== exceptId,
    );
  }, []);

  const resetDemo = useCallback(() => setState(freshState()), []);

  const value = useMemo<StoreValue>(
    () => ({
      ...state,
      hydrated,
      latestEvent: state.events[0] ?? null,
      pushEvent,
      simulateScan,
      overrideLog,
      addWhitelist,
      updateWhitelist,
      removeWhitelist,
      restoreWhitelist,
      toggleWhitelist,
      plateExists,
      resetDemo,
    }),
    [
      state,
      hydrated,
      pushEvent,
      simulateScan,
      overrideLog,
      addWhitelist,
      updateWhitelist,
      removeWhitelist,
      restoreWhitelist,
      toggleWhitelist,
      plateExists,
      resetDemo,
    ],
  );

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useAnpr(): StoreValue {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useAnpr must be used inside <AnprProvider>");
  return ctx;
}
