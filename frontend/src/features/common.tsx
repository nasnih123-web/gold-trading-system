import { usePrefs } from "@/app/prefs";
import { useBackend } from "@/hooks/useBackend";
import { useApi } from "@/hooks/useApi";
import { useI18n } from "@/i18n";
import { Notice } from "@/design-system/ui";
import type { AccountRow } from "@/services/api";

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
