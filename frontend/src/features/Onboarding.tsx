import { useState } from "react";
import { Check } from "lucide-react";
import { useI18n } from "@/i18n";
import { usePrefs } from "@/app/prefs";
import { Glass } from "@/design-system/glass";
import { Badge, Button, Notice, Segmented, Switch } from "@/design-system/ui";

export default function Onboarding() {
  const { L, t } = useI18n();
  const { prefs, set } = usePrefs();
  const [step, setStep] = useState(0);
  const [mk, setMk] = useState({ global: true, iran: true, coins: true });
  const steps = [L("Welcome", "خوش آمدید"), L("Language", "زبان"), L("Theme", "تم"), L("Desktop", "دسکتاپ"), L("Markets", "بازارها"), L("Data sources", "منابع داده"), L("Broker", "بروکر"), L("Risk policy", "سیاست ریسک"), L("Finish", "پایان")];
  const body = [
    <div key={0}><h2 className="text-[24px] font-bold">{t("appName")}</h2><p className="mt-2 text-fg-2">{L("A professional gold trading workstation. This is Phase 0: everything you see is a working interface on DEMO data. No broker is connected and no order can be sent.", "یک ایستگاه کاری حرفه‌ای معاملات طلا. این فاز صفر است: همه آنچه می‌بینید رابط کاربری کارا با داده نمایشی است. هیچ بروکری متصل نیست و هیچ سفارشی ارسال نمی‌شود.")}</p></div>,
    <Segmented key={1} label="lang" value={prefs.lang} onChange={(v) => set("lang", v)} options={[{ value: "fa", label: "فارسی (RTL)" }, { value: "en", label: "English (LTR)" }]} />,
    <Segmented key={2} label="theme" value={prefs.theme} onChange={(v) => set("theme", v)} options={[{ value: "dark", label: "Dark Graphite" }, { value: "light", label: "Light Pearl" }]} />,
    <div key={3} className="space-y-3"><div className="flex items-center justify-between"><span>Liquid Glass</span><Switch label="glass" checked={prefs.glass === "auto"} onChange={(v) => set("glass", v ? "auto" : "off")} /></div><div className="flex items-center justify-between"><span>{L("Reduced motion", "کاهش حرکت")}</span><Switch label="motion" checked={prefs.motion === "reduced"} onChange={(v) => set("motion", v ? "reduced" : "full")} /></div></div>,
    <div key={4} className="space-y-3">{(["global", "iran", "coins"] as const).map((k) => <div key={k} className="flex items-center justify-between"><span>{{ global: L("Global gold (XAU/USD)", "طلای جهانی"), iran: L("Iranian gold", "طلای ایران"), coins: L("Coins", "سکه") }[k]}</span><Switch label={k} checked={mk[k]} onChange={(v) => setMk((m) => ({ ...m, [k]: v }))} /></div>)}</div>,
    <Notice key={5}>{L("Data source configuration is part of Phase 1. A synthetic DEMO feed is used now.", "پیکربندی منبع داده در فاز یک. اکنون از منبع نمایشی استفاده می‌شود.")}</Notice>,
    <Notice key={6}>{L("Broker configuration (MT5 / Iranian platform) is part of Phase 1.", "پیکربندی بروکر (MT5 / پلتفرم ایرانی) در فاز یک.")}</Notice>,
    <Notice key={7} tone="warn">{L("Trading stays locked until you explicitly define and confirm risk limits. AI and strategies can never override them.", "معاملات تا زمان تعریف و تأیید صریح حدود ریسک قفل می‌ماند. AI و استراتژی‌ها هرگز نمی‌توانند آن را نادیده بگیرند.")}</Notice>,
    <div key={8} className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-full bg-[var(--pos-soft)] text-pos"><Check /></span><span>{L("All set. You can rerun this from Settings.", "همه چیز آماده است. می‌توانید از تنظیمات دوباره اجرا کنید.")}</span></div>,
  ];
  const last = step === steps.length - 1;
  return (
    <div className="fixed inset-0 z-[150] flex items-center justify-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label="Onboarding">
      <div className="pop-in w-full max-w-[720px]">
        <Glass radius={26} className="overflow-hidden">
          <div className="grid md:grid-cols-[200px_1fr]">
            <ol className="hidden border-e border-[var(--glass-border)] p-4 md:block">
              {steps.map((s, i) => <li key={s} className={`flex items-center gap-2 py-1.5 text-[12.5px] ${i === step ? "font-semibold text-gold" : i < step ? "text-fg-2" : "text-fg-3"}`}><span className={`num flex h-5 w-5 items-center justify-center rounded-full text-[10px] ${i <= step ? "bg-[var(--gold-soft)]" : "bg-surface-2"}`}>{i < step ? "✓" : i + 1}</span>{s}{(i === 5 || i === 6) && <Badge className="ms-auto">P1</Badge>}</li>)}
            </ol>
            <div className="flex min-h-[340px] flex-col p-6">
              <div className="mb-1 text-[12px] text-fg-3"><span className="num">{step + 1} / {steps.length}</span> · {steps[step]}</div>
              <div className="flex-1 py-4" key={step}><div className="page-enter">{body[step]}</div></div>
              <div className="flex items-center justify-between">
                <Button variant="ghost" onClick={() => set("onboarded", true)}>{L("Skip", "رد شدن")}</Button>
                <div className="flex gap-2">
                  <Button disabled={step === 0} onClick={() => setStep((s) => s - 1)}>{L("Back", "قبلی")}</Button>
                  <Button variant="primary" onClick={() => (last ? set("onboarded", true) : setStep((s) => s + 1))}>{last ? L("Finish", "پایان") : L("Next", "بعدی")}</Button>
                </div>
              </div>
            </div>
          </div>
        </Glass>
      </div>
    </div>
  );
}
