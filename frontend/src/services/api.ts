/**
 * Backend client. In the desktop app the Tauri shell supplies the base URL and per-launch token through the
 * `backend_config` command. In the web panel (dev) they come from VITE_GTS_API / VITE_GTS_TOKEN.
 * There is intentionally no function that submits orders.
 */
export interface BackendConfig { baseUrl: string; token: string; source: "tauri" | "env" }

interface TauriInternals { invoke: (cmd: string, args?: unknown) => Promise<unknown> }
declare global { interface Window { __TAURI_INTERNALS__?: TauriInternals } }

export const isTauri = () => typeof window !== "undefined" && !!window.__TAURI_INTERNALS__;

let cfg: Promise<BackendConfig> | null = null;
export function backendConfig(): Promise<BackendConfig> {
  if (!cfg) {
    cfg = (async () => {
      if (isTauri()) {
        const r = (await window.__TAURI_INTERNALS__!.invoke("backend_config")) as { base_url: string; token: string };
        return { baseUrl: r.base_url, token: r.token, source: "tauri" as const };
      }
      return { baseUrl: import.meta.env.VITE_GTS_API ?? "http://127.0.0.1:8765", token: import.meta.env.VITE_GTS_TOKEN ?? "", source: "env" as const };
    })();
  }
  return cfg;
}

export async function apiGet<T>(path: string, timeoutMs = 4000): Promise<T> {
  const c = await backendConfig();
  const ctl = new AbortController();
  const id = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${c.baseUrl}/api/v1${path}`, { headers: { "X-GTS-Token": c.token }, signal: ctl.signal });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return (await r.json()) as T;
  } finally { clearTimeout(id); }
}

export interface SystemHealth {
  phase: number; version: string; server_time_utc: string;
  components: { name: string; status: string; detail?: string | null }[];
  trading: { locked: boolean; reasons: string[] };
}
