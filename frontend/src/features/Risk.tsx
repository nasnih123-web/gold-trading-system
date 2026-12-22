import { useEffect, useState } from "react";
import { useBackend } from "@/hooks/useBackend";
import { apiGet, apiPost, apiPut, type RiskState } from "@/services/api";
import { Lock, ShieldCheck } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Field, Notice, PageHeader, Switch, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import ContractSection from "./ContractSpecs";
import DrawdownPanel from "./RiskDrawdown";

const FIELDS = [
  ["risk_per_trade", "Risk per trade (%)", "ریسک هر معامله (٪)"], ["daily_loss_limit", "Daily loss limit (%)", "حد زیان روزانه (٪)"],
  ["weekly_loss_limit", "Weekly loss limit (%)", "حد زیان هفتگی (٪)"], ["monthly_loss_limit", "Monthly loss limit (%)", "حد زیان ماهانه (٪)"],
  ["maximum_drawdown", "Maximum drawdown (%)", "حداکثر افت سرمایه (٪)"], ["maximum_positions", "Max open positions", "حداکثر موقعیت باز"],
  ["aggregate_risk_limit", "Max aggregate risk (%)", "حداکثر ریسک تجمعی (٪)"], ["maximum_leverage", "Max leverage (1:x)", "حداکثر اهرم (۱:x)"],
  ["consecutive_loss_limit", "Consecutive-loss threshold", "آستانه زیان‌های متوالی"],
] as const;
/** Increment 1 policy fields: optional (not needed to confirm), empty = not set. */
const EXTRA = [
  ["daily_drawdown_limit", "Daily drawdown limit (%)", "حد افت سرمایه روزانه (٪)"], ["weekly_drawdown_limit", "Weekly drawdown limit (%)", "حد افت سرمایه هفتگی (٪)"],
  ["slippage_buffer_ticks", "Slippage buffer (ticks)", "حاشیه لغزش (تیک)"], ["expected_holding_nights", "Expected holding (nights, for swap)", "مدت نگهداری مورد انتظار (شب، برای سواپ)"],
  ["quote_max_age_seconds", "Max quote age (s, default 300)", "حداکثر عمر قیمت (ثانیه، پیش‌فرض ۳۰۰)"],
] as const;
const INT_FIELDS = new Set(["maximum_positions", "consecutive_loss_limit", "expected_holding_nights", "quote_max_age_seconds"]);

export default function Risk() {
  const { L, t } = useI18n();
  const [vals, setVals] = useState<Record<string, string>>({});
  const [news, setNews] = useState(true);
  const [sessions, setSessions] = useState({ asia: false, london: true, ny: true });
  const be = useBackend();
  const [status, setStatus] = useState<RiskState["status"] | "OFFLINE">("OFFLINE");
  const [saving, setSaving] = useState(false);
  const [confirmedAt, setConfirmedAt] = useState<string | null>(null);
  const [phrase, setPhrase] = useState("");
  const [requireSl, setRequireSl] = useState(false);
  const confirm = async () => {
    try { const r = await apiPost<RiskState>("/trading/risk/confirm", { confirm: true, phrase }); setStatus(r.status); setConfirmedAt(r.confirmed_by_owner_at); setPhrase("");
      toast({ kind: "success", title: L("Risk policy CONFIRMED", "سیاست ریسک تأیید شد"), body: L("The gate now enforces these limits on paper orders. Live trading stays off.", "دروازه اکنون این حدود را روی سفارش کاغذی اعمال می‌کند. معامله واقعی خاموش می‌ماند.") }); }
    catch (e) { toast({ kind: "warn", title: L("Not confirmed", "تأیید نشد"), body: (e as Error).message }); }
  };
  useEffect(() => {
    if (be.status !== "up") return;
    apiGet<RiskState>("/trading/risk").then((r) => {
      setStatus(r.status);
      setVals(Object.fromEntries([...FIELDS, ...EXTRA].map(([k]) => [k, r[k as keyof RiskState] == null ? "" : String(r[k as keyof RiskState])])));
      setRequireSl(!!r.require_stop_loss);
      setConfirmedAt(r.confirmed_by_owner_at);
    }).catch(() => setStatus("OFFLINE"));
  }, [be.status]);
  const save = async () => {
    setSaving(true);
    try {
      const body: Record<string, unknown> = Object.fromEntries([...FIELDS, ...EXTRA].map(([k]) => [k, vals[k]?.trim() ? (INT_FIELDS.has(k) ? Number(vals[k]) : vals[k].trim()) : null]));
      body.require_stop_loss = requireSl;
      const r = await apiPut<RiskState>("/trading/risk/draft", body);
      setStatus(r.status); setConfirmedAt(null);
      toast({ kind: "success", title: L("Draft saved — NOT confirmed", "پیش‌نویس ذخیره شد — تأیید نشده"), body: L("Saving a draft drops any earlier confirmation. Confirm below to activate the policy for paper trading.", "ذخیره پیش‌نویس تأیید قبلی را حذف می‌کند. برای فعال شدن سیاست در معامله کاغذی، پایین تأیید کنید.") });
    } catch (e) { toast({ kind: "warn", title: L("Not saved", "ذخیره نشد"), body: (e as Error).message }); } finally { setSaving(false); }
  };
  const complete = FIELDS.every(([k]) => vals[k]?.trim());
  return (
    <div>
      <PageHeader title={t("risk")} demo={false} subtitle={L("The risk engine is independent of strategies and AI. Unknown state = fail closed.", "موتور ریسک مستقل از استراتژی و AI است. وضعیت نامعلوم = قفل.")} />
      <div className="mb-3 grid gap-3 md:grid-cols-3">
        <div className="panel flex items-center gap-3 p-4"><Lock className="text-warn" /><div><div className="text-[13px] font-semibold">{L("Live trading locked", "معاملات واقعی قفل است")}</div><div className="text-[12px] text-fg-3">{L("Paper orders pass through this risk gate", "سفارش‌های کاغذی از این دروازه ریسک عبور می‌کنند")}</div></div></div>
        <div className="panel flex items-center gap-3 p-4"><ShieldCheck className={complete ? "text-pos" : "text-fg-3"} /><div><div className="text-[13px] font-semibold">{L("Policy status", "وضعیت سیاست")}</div><div className="text-[12px] text-fg-3">{status === "CONFIRMED" ? L(`Confirmed ${confirmedAt ? confirmedAt.slice(0, 16).replace("T", " ") : ""} UTC`, `تأییدشده ${confirmedAt ? confirmedAt.slice(0, 16).replace("T", " ") : ""} UTC`) : status === "DRAFT" ? (complete ? L("Draft complete — not confirmed", "پیش‌نویس کامل — تأیید نشده") : L("Draft saved — incomplete", "پیش‌نویس ذخیره شده — ناقص")) : status === "OFFLINE" || status === "UNAVAILABLE" ? L("Backend/database unavailable", "Backend یا پایگاه داده در دسترس نیست") : L("Not configured", "پیکربندی نشده")}</div></div></div>
        <div className="panel p-4 text-[12px] text-fg-3">{L("Owner capital is under $100. With micro lots (0.01) on XAUUSD a single $1 move ≈ $1 P&L — limits must be set deliberately.", "سرمایه مالک زیر ۱۰۰ دلار است. با میکرولات (۰٫۰۱) در XAUUSD هر ۱ دلار حرکت ≈ ۱ دلار سود/زیان — حدود باید آگاهانه تعیین شوند.")}</div>
      </div>
      <div className="grid gap-3 xl:grid-cols-[1fr_380px]">
        <Card title={L("Limits", "محدودیت‌ها")} subtitle={L("Empty by design. No value is pre-filled or assumed.", "عمداً خالی. هیچ مقداری از پیش پر یا فرض نشده است.")}>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {FIELDS.map(([k, en, fa]) => <Field key={k} label={L(en, fa)}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" placeholder={L("not set", "تعیین نشده")} value={vals[k] ?? ""} onChange={(e) => setVals((v) => ({ ...v, [k]: e.target.value }))} />}</Field>)}
          </div>
          <div className="mt-4 mb-2 text-[12.5px] font-semibold">{L("Drawdown periods, costs and data freshness (optional)", "دوره‌های افت سرمایه، هزینه‌ها و تازگی داده (اختیاری)")}</div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {EXTRA.map(([k, en, fa]) => <Field key={k} label={L(en, fa)}>{(id) => <input id={id} className={`${inputCls} num`} inputMode="decimal" placeholder={L("not set", "تعیین نشده")} value={vals[k] ?? ""} onChange={(e) => setVals((v) => ({ ...v, [k]: e.target.value }))} />}</Field>)}
          </div>
          <div className="mt-3 flex items-center justify-between text-[13px]"><span>{L("Require a stop loss on every order", "الزام حد ضرر برای هر سفارش")}</span><Switch label={L("Require stop loss", "الزام حد ضرر")} checked={requireSl} onChange={setRequireSl} /></div>
          <p className="mt-2 text-[11.5px] text-fg-3">{L("Per-trade risk = (entry→stop distance + spread + slippage buffer) × volume × value per point, + round-trip commission + expected swap cost. Equity includes unrealized P&L from fresh quotes only.", "ریسک هر معامله = (فاصله ورود تا حد ضرر + اسپرد + حاشیه لغزش) × حجم × ارزش هر واحد قیمت + کمیسیون رفت‌وبرگشت + هزینه سواپ مورد انتظار. اکوئیتی شامل سود/زیان باز فقط با قیمت تازه است.")}</p>
        </Card>
        <div className="grid content-start gap-3">
          <Card title={L("Restrictions", "محدودیت‌های زمانی")}>
            <div className="flex items-center justify-between py-1.5 text-[13px]"><span>{L("Block trading ±30 min around high-impact news", "توقف معامله ±۳۰ دقیقه حول اخبار مهم")}</span><Switch label="news" checked={news} onChange={setNews} /></div>
            {(["asia", "london", "ny"] as const).map((s) => <div key={s} className="flex items-center justify-between py-1.5 text-[13px]"><span>{L("Allow session", "مجاز در جلسه")}: {s.toUpperCase()}</span><Switch label={s} checked={sessions[s]} onChange={(v) => setSessions((x) => ({ ...x, [s]: v }))} /></div>)}
          </Card>
          <Card title={L("Emergency stop policies", "سیاست‌های توقف اضطراری")}>
            <ul className="space-y-1.5 text-[12.5px] text-fg-2">
              <li>• {L("Daily limit hit → stop new trades until next session", "رسیدن به حد روزانه ← توقف معاملات جدید تا جلسه بعد")}</li>
              <li>• {L("Broker disconnect / unknown order state → freeze and reconcile", "قطع بروکر / وضعیت نامعلوم سفارش ← توقف و تطبیق")}</li>
              <li>• {L("Data feed stale → no new signals", "داده قدیمی ← بدون سیگنال جدید")}</li>
            </ul>
            <Badge className="mt-2">{L("Drawdown (overall/daily/weekly), loss limits, margin, max positions/risk/leverage and consecutive losses are enforced on paper orders and re-checked before a pending order fills; news/session filters are not yet", "افت سرمایه (کلی/روزانه/هفتگی)، حد زیان، مارجین، حداکثر موقعیت/ریسک/اهرم و زیان متوالی روی سفارش کاغذی اعمال و پیش از فعال‌شدن سفارش معلق دوباره بررسی می‌شوند؛ فیلتر خبر/جلسه هنوز نه")}</Badge>
          </Card>
          <Notice tone="warn">{L("Confirming activates the policy gate for paper orders and is one precondition for live trading; it never enables live trading by itself.", "تأیید، دروازه سیاست را برای سفارش کاغذی فعال می‌کند و یکی از پیش‌شرط‌های معامله واقعی است؛ به‌تنهایی هرگز معامله واقعی را فعال نمی‌کند.")}</Notice>
          <input aria-label={L("Confirmation phrase", "عبارت تأیید")} dir="ltr" className={inputCls} placeholder="I CONFIRM THESE RISK LIMITS" value={phrase} onChange={(e) => setPhrase(e.target.value)} />
          <Button onClick={confirm} disabledReason={status !== "DRAFT" ? L("Save a draft first", "ابتدا پیش‌نویس را ذخیره کنید") : phrase !== "I CONFIRM THESE RISK LIMITS" ? L("Type the phrase exactly", "عبارت را دقیق تایپ کنید") : undefined}>{L("Confirm risk limits", "تأیید محدودیت‌های ریسک")}</Button>
          <Button variant="primary" onClick={save} disabledReason={saving ? L("Saving…", "در حال ذخیره…") : status === "OFFLINE" || status === "UNAVAILABLE" ? L("Backend/database unavailable", "Backend یا پایگاه داده در دسترس نیست") : undefined}>{L("Save draft", "ذخیره پیش‌نویس")}</Button>
        </div>
      </div>
      <div className="mt-3"><DrawdownPanel /></div>
      <ContractSection />
    </div>
  );
}
