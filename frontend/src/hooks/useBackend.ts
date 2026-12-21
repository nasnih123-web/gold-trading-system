import { createContext, createElement, useContext, useEffect, useState, type ReactNode } from "react";
import { apiGet, type SystemHealth } from "@/services/api";

export type BackendState = { status: "checking" | "up" | "down"; health: SystemHealth | null; error?: string; checkedAt: Date | null };

/** Polls /health/system every 10s. Fail closed: anything but a valid response is "down". */
function usePollBackend(): BackendState {
  const [s, setS] = useState<BackendState>({ status: "checking", health: null, checkedAt: null });
  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const h = await apiGet<SystemHealth>("/health/system");
        if (alive) setS({ status: "up", health: h, checkedAt: new Date() });
      } catch (e) {
        if (alive) setS({ status: "down", health: null, error: String(e), checkedAt: new Date() });
      }
    };
    tick();
    const id = setInterval(tick, 10_000);
    return () => { alive = false; clearInterval(id); };
  }, []);
  return s;
}

export function useClock(ms = 1000) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => { const id = setInterval(() => setNow(new Date()), ms); return () => clearInterval(id); }, [ms]);
  return now;
}

export function useTick(ms = 3000) {
  const [n, setN] = useState(0);
  useEffect(() => { const id = setInterval(() => setN((x) => x + 1), ms); return () => clearInterval(id); }, [ms]);
  return n;
}

export function useMediaQuery(q: string) {
  const [m, setM] = useState(() => typeof window !== "undefined" && window.matchMedia(q).matches);
  useEffect(() => { const mq = window.matchMedia(q); const f = () => setM(mq.matches); mq.addEventListener("change", f); return () => mq.removeEventListener("change", f); }, [q]);
  return m;
}

const BackendCtx = createContext<BackendState>({ status: "checking", health: null, checkedAt: null });
export function BackendProvider({ children }: { children: ReactNode }) {
  return createElement(BackendCtx.Provider, { value: usePollBackend() }, children);
}
export const useBackend = () => useContext(BackendCtx);
