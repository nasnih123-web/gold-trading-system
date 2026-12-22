import { useCallback, useEffect, useState } from "react";
import { PauseCircle, PlayCircle, TrendingDown } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, DemoBadge, Notice, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, type DrawdownPolicy, type DrawdownStateRow } from "@/services/api";

export const RESUME_PHRASE = "RESUME TRADING";
export interface ResumeBody { account_id: string; phrase: string; reset_high_water_mark: boolean; note: string | null }
const POLICIES: DrawdownPolicy[] = ["OVERALL", "DAILY", "WEEKLY"];

/** Drawdown state per paper account: equity (or UNVERIFIED), high-water mark, drawdown vs. each limit, halt and the
 *  owner's resume flow. Pure view: the container below loads /trading/risk/state and posts /trading/risk/resume. */
export function DrawdownPanelView({ rows, onResume, busy = false }: { rows: DrawdownStateRow[]; onResume: (b: ResumeBody) => void; busy?: boolean }) {
  const { L } = useI18n();
  const [phrase, setPhrase] = useState<Record<string, string>>({});
  const [reset, setReset] = useState<Record<string, boolean>>({});
  const [note, setNote] = useState<Record<string, string>>({});
  const label = (p: DrawdownPolicy) => ({ OVERALL: L("Overall (from peak)", "کلی (از اوج)"), DAILY: L("Daily (UTC day)", "روزانه (روز UTC)"), WEEKLY: L("Weekly (ISO week, UTC)", "هفتگی (هفته ISO، UTC)") })[p];
  if (!rows.length) return <p className="text-[12.5px] text-fg-3">{L("No paper account yet.", "هنوز حساب کاغذی وجود ندارد.")}</p>;
  return (
    <div className="grid gap-3">
      {rows.map((r) => {
        const d = r.drawdown;
        const eqOk = r.equity.status === "VALID";
        return (
          <section key={r.account_id} aria-label={`${L("Drawdown", "افت سرمایه")} ${r.alias}`} className="rounded-[12px] border border-line p-3">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="text-[13px] font-semibold">{r.alias}</span>
              {d.halted ? <Badge tone="neg"><PauseCircle size={13} aria-hidden /> {L("HALTED", "متوقف")}</Badge> : <Badge tone="pos">{L("Trading allowed", "معامله مجاز")}</Badge>}
              <Badge tone={eqOk ? "teal" : "warn"}>{eqOk ? L("Equity VALID", "اکوئیتی معتبر") : L("Equity UNVERIFIED", "اکوئیتی تأییدنشده")}</Badge>
              {r.equity.demo_derived && <DemoBadge />}
            </div>
            <dl className="grid grid-cols-2 gap-2 text-[12px] md:grid-cols-4">
              <div><dt className="text-fg-3">{L("Equity", "اکوئیتی")}</dt><dd className="num" dir="ltr">{r.equity.equity ?? "—"} {r.equity.currency}</dd></div>
              <div><dt className="text-fg-3">{L("High-water mark", "بالاترین سطح سرمایه")}</dt><dd className="num" dir="ltr">{d.high_water_mark ?? "—"}</dd></div>
              <div><dt className="text-fg-3">{L("Free margin", "مارجین آزاد")}</dt><dd className="num" dir="ltr">{r.equity.free_margin ?? "—"}</dd></div>
              <div><dt className="text-fg-3">{L("Equity as of", "زمان اکوئیتی")}</dt><dd className="num" dir="ltr">{r.equity.as_of.slice(0, 19).replace("T", " ")} UTC</dd></div>
            </dl>
            {!eqOk && <Notice tone="warn"><span dir="auto">{L("No equity is computed: ", "اکوئیتی محاسبه نمی‌شود: ")}{r.equity.problems.join("; ")}</span></Notice>}
            <table className="mt-2 w-full text-[12px]">
              <caption className="sr-only">{L("Drawdown by policy", "افت سرمایه به تفکیک سیاست")}</caption>
              <thead><tr className="text-fg-3"><th className="text-start font-normal">{L("Policy", "سیاست")}</th><th className="text-end font-normal">{L("Current", "فعلی")}</th><th className="text-end font-normal">{L("Limit", "حد")}</th></tr></thead>
              <tbody>{POLICIES.map((p) => <tr key={p}><td>{label(p)}</td><td className="num text-end" dir="ltr">{d.drawdown_pct ? `${d.drawdown_pct[p]}%` : "—"}</td><td className="num text-end" dir="ltr">{r.limits[p] ? `${r.limits[p]}%` : L("not set", "تعیین نشده")}</td></tr>)}</tbody>
            </table>
            {d.halted && (
              <div className="mt-3 grid gap-2">
                <Notice tone="neg"><span dir="auto"><TrendingDown size={13} className="inline" aria-hidden /> {d.halt_policy} · {d.halt_reason} · {d.halted_at?.slice(0, 19).replace("T", " ")} UTC</span></Notice>
                <p className="text-[11.5px] text-fg-3">{L("New orders and pending activations are blocked. Daily/weekly halts can be resumed in the next period; an overall halt needs an explicit reset of the high-water mark to the current equity. Every resume is audited.", "سفارش جدید و فعال‌شدن سفارش معلق مسدود است. توقف روزانه/هفتگی در دوره بعد قابل ازسرگیری است؛ توقف کلی نیازمند بازنشانی صریح بالاترین سطح سرمایه به اکوئیتی فعلی است. هر ازسرگیری ثبت ممیزی می‌شود.")}</p>
                <input aria-label={L("Resume phrase", "عبارت ازسرگیری")} dir="ltr" className={inputCls} placeholder={RESUME_PHRASE} value={phrase[r.account_id] ?? ""} onChange={(e) => setPhrase({ ...phrase, [r.account_id]: e.target.value })} />
                <input aria-label={L("Resume note", "یادداشت ازسرگیری")} className={inputCls} placeholder={L("Why you resume (optional)", "دلیل ازسرگیری (اختیاری)")} value={note[r.account_id] ?? ""} onChange={(e) => setNote({ ...note, [r.account_id]: e.target.value })} />
                {d.halt_policy === "OVERALL" && <label className="flex items-start gap-2 text-[12px]"><input type="checkbox" checked={!!reset[r.account_id]} onChange={(e) => setReset({ ...reset, [r.account_id]: e.target.checked })} />{L("Reset the high-water mark to the current equity (accept the loss)", "بالاترین سطح سرمایه را به اکوئیتی فعلی بازنشانی کن (پذیرش زیان)")}</label>}
                <Button icon={<PlayCircle size={15} />} disabledReason={busy ? "…" : (phrase[r.account_id] ?? "") !== RESUME_PHRASE ? L("Type the phrase exactly", "عبارت را دقیق تایپ کنید") : undefined}
                  onClick={() => onResume({ account_id: r.account_id, phrase: RESUME_PHRASE, reset_high_water_mark: !!reset[r.account_id], note: note[r.account_id]?.trim() || null })}>{L("Resume trading", "ازسرگیری معامله")}</Button>
              </div>
            )}
          </section>
        );
      })}
    </div>
  );
}

export default function DrawdownPanel() {
  const { L } = useI18n();
  const be = useBackend();
  const [rows, setRows] = useState<DrawdownStateRow[]>([]);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => apiGet<DrawdownStateRow[]>("/trading/risk/state").then(setRows).catch(() => setRows([])), []);
  useEffect(() => { if (be.status !== "up") return; void load(); const id = setInterval(load, 15_000); return () => clearInterval(id); }, [be.status, load]);
  const resume = async (b: ResumeBody) => {
    setBusy(true);
    try { await apiPost("/trading/risk/resume", b); toast({ kind: "success", title: L("Trading resumed", "معامله از سر گرفته شد") }); await load(); }
    catch (e) { toast({ kind: "warn", title: L("Not resumed", "از سر گرفته نشد"), body: (e as Error).message }); } finally { setBusy(false); }
  };
  return (
    <Card title={L("Drawdown & halt", "افت سرمایه و توقف")} subtitle={L("Persisted high-water mark; survives restarts. Computed only from fresh quotes and complete specs.", "بالاترین سطح سرمایه ذخیره می‌شود و با راه‌اندازی مجدد از بین نمی‌رود. فقط با قیمت تازه و مشخصات کامل محاسبه می‌شود.")}>
      {be.status !== "up" ? <p className="text-[12.5px] text-fg-3">{L("Backend is not reachable.", "Backend در دسترس نیست.")}</p> : <DrawdownPanelView rows={rows} onResume={resume} busy={busy} />}
    </Card>
  );
}
