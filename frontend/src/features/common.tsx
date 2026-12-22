import { usePrefs } from "@/app/prefs";
import { useBackend } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import { useI18n } from "@/i18n";
import { Badge, Notice } from "@/design-system/ui";
import type { AccountRow, Provenance, QuoteRow } from "@/services/api";

/** Real accounts from the backend plus the one selected in the top bar (falls back to the first). */
export function useAccounts(intervalMs = 20000) {
  const be = useBackend();
  const { prefs } = usePrefs();
  const st = useApi<AccountRow[]>(be.status === "up" ? "/accounts" : null, intervalMs);
  const list = st.data ?? [];
  const selected = list.find((a) => a.id === prefs.accountId) ?? list[0] ?? null;
  return { ...st, list, selected, online: be.status === "up" };
}

export function OfflineNotice() {
  const { L } = useI18n();
  const be = useBackend();
  if (be.status === "up") return null;
  return <div className="mb-3"><Notice tone="warn">{be.status === "checking" ? L("Connecting to the local backend…", "در حال اتصال به Backend محلی…") : L("The local backend is not reachable. Nothing below is live; values are empty rather than invented.", "Backend محلی در دسترس نیست. هیچ‌چیز زیر زنده نیست؛ مقادیر خالی‌اند، نه ساختگی.")}</Notice></div>;
}

export const n = (v: string | number | null | undefined) => (v == null || v === "" ? NaN : Number(v));
export const tone = (v: number) => (v > 0 ? "pos" : v < 0 ? "neg" : undefined);

/** Provenance label (mission rule 4). Only REAL / *_VERIFIED / MANUAL get a non-warning colour. */
export function ProvenanceBadge({ p }: { p?: Provenance | string | null }) {
  const tone = p === "REAL" || p === "PROVIDER_VERIFIED" ? "pos" : p === "USER_VERIFIED" || p === "MANUAL" ? "teal" : "warn";
  return <Badge tone={tone}>{p ?? "UNDECLARED"}</Badge>;
}

/** Freshness of a quote: FRESH / STALE (with age) / NO_TIMESTAMP / FUTURE. */
export function StalenessBadge({ q }: { q?: QuoteRow }) {
  const { L } = useI18n();
  const st = q?.staleness;
  if (!st) return <span className="text-fg-3">—</span>;
  const age = st.age_seconds == null ? "" : st.age_seconds < 120 ? ` ${Math.round(st.age_seconds)}s` : st.age_seconds < 7200 ? ` ${Math.round(st.age_seconds / 60)}m` : ` ${Math.round(st.age_seconds / 3600)}h`;
  const label = st.state === "FRESH" ? L("Fresh", "تازه") : st.state === "STALE" ? L("Stale", "کهنه") : st.state === "FUTURE" ? L("Future time", "زمان آینده") : L("No time", "بدون زمان");
  return <span title={`${st.state}; max ${st.max_age_seconds}s`}><Badge tone={st.state === "FRESH" ? "pos" : "warn"}>{label}{age}</Badge></span>;
}

export function QualityBadge({ q }: { q?: QuoteRow }) {
  const s = q?.quality?.score;
  if (s == null) return <span className="text-fg-3">—</span>;
  return <span title={(q?.quality?.reasons ?? []).join("\n")}><Badge tone={s >= 80 ? "pos" : s >= 50 ? "gold" : "warn"}>{s}</Badge></span>;
}
