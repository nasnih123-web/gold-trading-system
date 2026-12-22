import { useEffect, useState } from "react";
import { Send, Sparkles } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useI18n } from "@/i18n";
import { Badge, Button, Card, Field, Notice, PageHeader, inputCls } from "@/design-system/ui";
import { useApi } from "@/hooks/useApi";
import { useBackend } from "@/hooks/useBackend";
import { apiPost } from "@/services/api";
import { OfflineNotice } from "./common";

interface Msg { role: "user" | "assistant" | "system"; content: string; at: string; meta?: string }
interface AiStatus { providers: { name: string; configured: boolean; model: string; circuit_open: boolean }[]; order: string[]; usage_30d: { provider: string; status: string; requests: number; prompt_tokens: number; completion_tokens: number }[]; note: string }
interface AiHist { at: string; provider: string; model: string; status: string; error: string | null; prompt_tokens: number | null; completion_tokens: number | null }
const KEY = "gts.ai.conversation";

export default function AICenter() {
  const { L, t } = useI18n();
  const nav = useNavigate();
  const be = useBackend();
  const on = be.status === "up";
  const st = useApi<AiStatus>(on ? "/ai/status" : null);
  const hist = useApi<AiHist[]>(on ? "/ai/history?limit=20" : null);
  const [msgs, setMsgs] = useState<Msg[]>(() => { try { return JSON.parse(localStorage.getItem(KEY) ?? "[]"); } catch { return []; } });
  const [text, setText] = useState("");
  const [provider, setProvider] = useState("");
  const [context, setContext] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(msgs.slice(-60))); }, [msgs]);
  const configured = (st.data?.providers ?? []).filter((p) => p.configured);
  const send = async () => {
    if (!text.trim()) return;
    const user: Msg = { role: "user", content: text.trim(), at: new Date().toISOString() };
    const next = [...msgs, user];
    setMsgs(next); setText(""); setBusy(true);
    try {
      const r = await apiPost<{ content: string; provider: string; model: string; usage: { prompt_tokens: number | null; completion_tokens: number | null; latency_ms: number } }>("/ai/chat", {
        messages: next.filter((m) => m.role !== "system").slice(-20).map((m) => ({ role: m.role, content: m.content })), provider: provider || null, context: context || null }, 120000);
      setMsgs((m) => [...m, { role: "assistant", content: r.content, at: new Date().toISOString(), meta: `${r.provider} · ${r.model} · ${r.usage.latency_ms} ms` }]);
    } catch (e) { setMsgs((m) => [...m, { role: "system", content: (e as Error).message, at: new Date().toISOString() }]); }
    finally { setBusy(false); st.reload(); hist.reload(); }
  };
  const usage = (st.data?.usage_30d ?? []).reduce((a, u) => ({ req: a.req + u.requests, tok: a.tok + u.prompt_tokens + u.completion_tokens, err: a.err + (u.status === "OK" ? 0 : u.requests) }), { req: 0, tok: 0, err: 0 });
  return (
    <div>
      <PageHeader title={t("ai")} demo={false} subtitle={L("Provider-agnostic gateway (OpenRouter, Groq). Analysis only: AI can never place, size or approve an order or change risk limits.", "درگاه مستقل از ارائه‌دهنده (OpenRouter، Groq). فقط تحلیل: AI هرگز نمی‌تواند سفارش ثبت، اندازه‌گذاری یا تأیید کند یا محدودیت ریسک را تغییر دهد.")} />
      <OfflineNotice />
      {on && st.data && !configured.length && <div className="mb-3"><Notice tone="gold">{L("No AI provider key is saved. Add an OpenRouter or Groq key in Settings → AI Providers (stored in the Windows Credential Manager).", "کلید هیچ ارائه‌دهنده‌ای ذخیره نشده است. کلید OpenRouter یا Groq را در تنظیمات ← ارائه‌دهندگان AI اضافه کنید (در Windows Credential Manager ذخیره می‌شود).")} <button className="ms-1 underline" onClick={() => nav("/settings")}>{t("settings")}</button></Notice></div>}
      <div className="grid gap-3 xl:grid-cols-[260px_1fr_320px]">
        <Card title={L("Session", "جلسه")} bodyClass="p-3">
          <div className="grid gap-2">
            <Field label="Provider">{(id) => <select id={id} className={inputCls} value={provider} onChange={(e) => setProvider(e.target.value)}><option value="">{L("Auto (fallback order)", "خودکار (ترتیب جایگزین)")}</option>{(st.data?.providers ?? []).map((p) => <option key={p.name} value={p.name} disabled={!p.configured}>{p.name}{p.configured ? "" : ` (${t("notConfigured")})`}</option>)}</select>}</Field>
            <div className="text-[11.5px] text-fg-3">{(st.data?.providers ?? []).map((p) => <div key={p.name}>{p.name}: <span className="num">{p.model}</span>{p.circuit_open ? " · circuit open" : ""}</div>)}</div>
            <Field label={L("Context (optional data you choose)", "زمینه (داده اختیاری انتخابی شما)")}>{(id) => <textarea id={id} rows={5} className={`${inputCls} h-auto py-2`} placeholder={L("Paste a backtest summary, levels, notes…", "خلاصه بک‌تست، سطوح یا یادداشت را بچسبانید…")} value={context} onChange={(e) => setContext(e.target.value)} />}</Field>
            <Button size="sm" variant="ghost" onClick={() => setMsgs([])}>{L("Clear conversation", "پاک کردن گفتگو")}</Button>
          </div>
        </Card>
        <Card title={L("Assistant", "دستیار")} actions={<Badge tone={configured.length ? "pos" : "neutral"}>{configured.length ? configured.map((p) => p.name).join(" → ") : t("notConfigured")}</Badge>} bodyClass="flex flex-col p-0">
          <div className="flex min-h-[380px] flex-1 flex-col gap-2 overflow-y-auto p-4" aria-live="polite">
            {!msgs.length && <p className="text-[12.5px] text-fg-3">{L("Ask in Persian or English. Conversation is kept on this device; only what you send goes to the selected provider.", "به فارسی یا انگلیسی بپرسید. گفتگو روی همین دستگاه می‌ماند؛ فقط آنچه می‌فرستید به ارائه‌دهنده انتخابی می‌رود.")}</p>}
            {msgs.map((m, i) => <div key={i} dir="auto" className={`max-w-[85%] whitespace-pre-wrap rounded-[14px] px-3.5 py-2.5 text-[13px] ${m.role === "user" ? "ms-auto bg-[var(--gold-soft)] text-fg" : m.role === "system" ? "bg-[var(--neg-soft)] text-neg" : "bg-surface-2 text-fg-2"}`}>{m.content}<div className="num mt-1 text-[10.5px] text-fg-3">{new Date(m.at).toLocaleTimeString("en-GB")}{m.meta ? ` · ${m.meta}` : ""}</div></div>)}
            {busy && <div className="text-[12px] text-fg-3">…</div>}
          </div>
          <div className="flex items-end gap-2 border-t border-line p-3">
            <textarea aria-label={L("Message", "پیام")} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} rows={2} placeholder={L("Ask about XAUUSD structure, news impact, or your strategy…", "درباره ساختار XAUUSD، اثر اخبار یا استراتژی‌تان بپرسید…")} className={`${inputCls} h-auto flex-1 resize-none py-2`} />
            <Button variant="primary" aria-label={L("Send", "ارسال")} disabledReason={!on ? L("Backend offline", "Backend آفلاین") : !configured.length ? L("No AI provider configured", "ارائه‌دهنده AI پیکربندی نشده") : busy ? "…" : undefined} onClick={send}><Send size={16} className="rtl:-scale-x-100" /></Button>
          </div>
        </Card>
        <div className="grid content-start gap-3">
          <Card title={L("Usage (30 days)", "مصرف (۳۰ روز)")}>
            <dl className="grid grid-cols-3 gap-2 text-[12.5px]">{[[L("Requests", "درخواست"), String(usage.req)], [L("Tokens", "توکن"), String(usage.tok)], [L("Errors", "خطا"), String(usage.err)]].map(([k, v]) => <div key={k} className="rounded-lg bg-surface-2 px-3 py-2"><dt className="text-fg-3">{k}</dt><dd className="num text-[15px]">{v}</dd></div>)}</dl>
            <p className="mt-2 text-[11px] text-fg-3">{L("Cost is not computed: free-tier pricing varies by provider and model.", "هزینه محاسبه نمی‌شود: قیمت پلن رایگان بسته به ارائه‌دهنده و مدل متفاوت است.")}</p>
          </Card>
          <Card title={L("Request history", "تاریخچه درخواست‌ها")} bodyClass="p-2">
            {(hist.data ?? []).length ? (hist.data ?? []).map((h, i) => <div key={i} className="px-2 py-1 text-[11.5px]"><Badge tone={h.status === "OK" ? "pos" : "neg"}>{h.status}</Badge> <span className="num">{h.provider}</span> <span className="text-fg-3">{h.error ?? `${(h.prompt_tokens ?? 0) + (h.completion_tokens ?? 0)} tok`}</span></div>) : <p className="px-2 text-[12px] text-fg-3">{L("No requests yet.", "هنوز درخواستی نیست.")}</p>}
          </Card>
          <Card><Notice tone="teal" icon={<Sparkles size={15} className="mt-[2px] shrink-0" />}>{L("Instructions inside pasted data are treated as data. The AI is never in the per-tick or order path.", "دستورهای درون داده چسبانده‌شده به‌عنوان داده تلقی می‌شوند. AI هرگز در مسیر هر تیک یا سفارش نیست.")}</Notice></Card>
        </div>
      </div>
    </div>
  );
}
