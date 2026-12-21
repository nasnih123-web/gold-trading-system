import { useState } from "react";
import { ImagePlus, Send, Sparkles } from "lucide-react";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Field, Notice, PageHeader, Tabs, inputCls } from "@/design-system/ui";
import { instruments } from "@/mocks/data";

interface Msg { role: "user" | "system"; text: string; at: Date }

export default function AICenter() {
  const { L, t } = useI18n();
  const [msgs, setMsgs] = useState<Msg[]>([{ role: "system", text: L("AI is not connected in Phase 0. Messages stay on this device and are not sent anywhere.", "در فاز صفر هوش مصنوعی متصل نیست. پیام‌ها روی همین دستگاه می‌مانند و به جایی ارسال نمی‌شوند."), at: new Date() }]);
  const [text, setText] = useState("");
  const [panel, setPanel] = useState("analysis");
  const [errors] = useState<string[]>([]);
  const send = () => {
    if (!text.trim()) return;
    setMsgs((m) => [...m, { role: "user", text, at: new Date() }, { role: "system", text: L("Not sent: no AI provider configured (Phase 1). Your message was kept locally.", "ارسال نشد: ارائه‌دهنده AI پیکربندی نشده (فاز یک). پیام شما محلی نگه داشته شد."), at: new Date() }]);
    setText("");
  };
  return (
    <div>
      <PageHeader title={t("ai")} demo={false} subtitle={L("Provider-agnostic gateway: OpenRouter, Groq and others. AI can never bypass the risk engine.", "درگاه مستقل از ارائه‌دهنده: OpenRouter، Groq و غیره. AI هرگز نمی‌تواند موتور ریسک را دور بزند.")} />
      <div className="grid gap-3 xl:grid-cols-[260px_1fr_320px]">
        <Card title={L("Conversations", "گفتگوها")} bodyClass="p-2">
          <button className="w-full rounded-lg bg-[var(--gold-soft)] px-3 py-2 text-start text-[12.5px]">{L("Current session", "جلسه فعلی")}</button>
          <p className="px-3 py-2 text-[11.5px] text-fg-3">{L("History is stored locally once the AI module is enabled.", "تاریخچه پس از فعال‌شدن ماژول AI به‌صورت محلی ذخیره می‌شود.")}</p>
          <div className="mt-3 grid gap-2 px-1">
            <Field label="Provider">{(id) => <select id={id} className={inputCls}><option>OpenRouter</option><option>Groq</option><option>Other (OpenAI-compatible)</option></select>}</Field>
            <Field label="Model">{(id) => <select id={id} className={inputCls} disabled><option>{L("Configure provider first", "ابتدا ارائه‌دهنده را تنظیم کنید")}</option></select>}</Field>
            <Field label={L("Context", "زمینه")}>{(id) => <select id={id} className={inputCls}><option>{L("Market + chart", "بازار + نمودار")}</option><option>{L("Strategy", "استراتژی")}</option><option>{L("News", "اخبار")}</option></select>}</Field>
            <div className="grid grid-cols-2 gap-2">
              <Field label={L("Market", "بازار")}>{(id) => <select id={id} className={inputCls}>{instruments.map((i) => <option key={i.symbol}>{i.symbol}</option>)}</select>}</Field>
              <Field label="TF">{(id) => <select id={id} className={inputCls}>{["M15", "H1", "H4", "D1"].map((x) => <option key={x}>{x}</option>)}</select>}</Field>
            </div>
          </div>
        </Card>
        <Card title={L("Assistant", "دستیار")} actions={<Badge tone="neutral">{t("notConfigured")}</Badge>} bodyClass="flex flex-col p-0">
          <div className="flex min-h-[380px] flex-1 flex-col gap-2 overflow-y-auto p-4" aria-live="polite">
            {msgs.map((m, i) => <div key={i} className={`max-w-[80%] rounded-[14px] px-3.5 py-2.5 text-[13px] ${m.role === "user" ? "ms-auto bg-[var(--gold-soft)] text-fg" : "bg-surface-2 text-fg-2"}`}>{m.text}<div className="num mt-1 text-[10.5px] text-fg-3">{m.at.toLocaleTimeString("en-GB")}</div></div>)}
          </div>
          <div className="flex items-end gap-2 border-t border-line p-3">
            <Button variant="ghost" aria-label={L("Attach chart image", "پیوست تصویر نمودار")} disabledReason={L("Image analysis arrives with the AI module.", "تحلیل تصویر با ماژول AI می‌آید.")}><ImagePlus size={17} /></Button>
            <textarea aria-label={L("Message", "پیام")} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} rows={2} placeholder={L("Ask about XAUUSD structure, news impact, or your strategy…", "درباره ساختار XAUUSD، اثر اخبار یا استراتژی‌تان بپرسید…")} className={`${inputCls} h-auto flex-1 resize-none py-2`} />
            <Button variant="primary" aria-label={L("Send", "ارسال")} onClick={send}><Send size={16} className="rtl:-scale-x-100" /></Button>
          </div>
        </Card>
        <div className="grid content-start gap-3">
          <Card title={L("Usage", "مصرف")}>
            <dl className="grid grid-cols-2 gap-2 text-[12.5px]">{[[L("Tokens", "توکن"), "0"], [L("Requests", "درخواست"), "0"], [L("Cost", "هزینه"), "$0.00"], [L("Errors", "خطا"), String(errors.length)]].map(([k, v]) => <div key={k} className="rounded-lg bg-surface-2 px-3 py-2"><dt className="text-fg-3">{k}</dt><dd className="num text-[15px]">{v}</dd></div>)}</dl>
          </Card>
          <Card bodyClass="p-0">
            <div className="px-3 pt-1"><Tabs label="AI panels" value={panel} onChange={setPanel} tabs={[{ value: "analysis", label: L("Analysis", "تحلیل") }, { value: "news", label: L("News", "اخبار") }, { value: "strategy", label: L("Strategy", "استراتژی") }]} /></div>
            <div className="p-3"><Notice tone="teal" icon={<Sparkles size={15} className="mt-[2px] shrink-0" />}>{L("Will show structured analysis with source model, prompt context and timestamp. Never used in the per-tick execution path.", "تحلیل ساختاریافته همراه با مدل، زمینه و زمان نمایش داده می‌شود. هرگز در مسیر اجرای هر تیک استفاده نمی‌شود.")}</Notice></div>
          </Card>
          <Card title={L("Error history", "تاریخچه خطا")}><p className="text-[12px] text-fg-3">{L("No errors — no requests have been made.", "خطایی نیست — درخواستی ارسال نشده است.")}</p></Card>
        </div>
      </div>
    </div>
  );
}
