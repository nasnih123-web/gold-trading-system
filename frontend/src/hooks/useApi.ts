import { useCallback, useEffect, useRef, useState } from "react";
import { apiGet } from "@/services/api";

export interface ApiState<T> { data: T | null; error: string | null; loading: boolean; reload: () => void }

/** GET a backend path; optional polling. Fails soft: `error` carries the reason, `data` stays null (honest empty state). */
export function useApi<T>(path: string | null, intervalMs = 0): ApiState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(!!path);
  const [n, setN] = useState(0);
  const alive = useRef(true);
  const reload = useCallback(() => setN((x) => x + 1), []);
  useEffect(() => {
    alive.current = true;
    if (!path) { setLoading(false); return; }
    let timer: ReturnType<typeof setInterval> | undefined;
    const run = async () => {
      try { const d = await apiGet<T>(path, 8000); if (alive.current) { setData(d); setError(null); } }
      catch (e) { if (alive.current) setError(String((e as Error).message ?? e)); }
      finally { if (alive.current) setLoading(false); }
    };
    run();
    if (intervalMs > 0) timer = setInterval(run, intervalMs);
    return () => { alive.current = false; if (timer) clearInterval(timer); };
  }, [path, intervalMs, n]);
  return { data, error, loading, reload };
}
