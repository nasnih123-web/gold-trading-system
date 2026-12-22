import { useState } from "react";
import { useI18n } from "@/i18n";
import { Badge, Button, Field, Notice, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiPost } from "@/services/api";

/** Increment 8: Live Safety Gate checklist + owner approval workflow. This build has no live adapter: the gate status is
 * always LIVE_ADAPTER_NOT_INCLUDED and nothing on this panel can send an order. */
export interface GateCheck { id: string; ok: boolean; detail: string }
export interface LiveGate { allowed: boolean; status: string; checks: GateCheck[]; failed: string[]; real_adapters: string[]; evaluated_at: string }
export interface LiveApproval { id: string; broker: string; account_ref: string; symbols: string[]; status: string; requested_at: string;
  approved_at: string | null; expires_at: string | null; revoked_at: string | null; revoke_reason: string | null; phrase: string }

const LABELS: Record<string, [string, string]> = {
  owner_approval: ["Owner approval", "تأیید مالک"], broker_verified: ["Broker verified", "تأیید بروکر"],
  account_verified: ["Account verified", "تأیید حساب"], provider_verified: ["Data provider verified", "تأیید تأمین‌کننده داده"],
  specs_verified: ["Verified contract specs", "مشخصات قرارداد تأییدشده"], risk_policy: ["Complete risk policy", "سیاست ریسک کامل"],
  live_reconciliation: ["Live reconciliation", "تطبیق زنده"], emergency_stop: ["Emergency stop", "توقف اضطراری"],
  idempotency: ["Idempotency", "یکتایی سفارش"], order_state_recovery: ["Order state recovery", "بازیابی وضعیت سفارش"],
  audit_trail: ["Audit trail", "ردگیری ممیزی"], secure_secrets: ["Secure secrets", "نگهداری امن اسرار"],
  explicit_live_mode: ["Explicit live mode", "حالت واقعی صریح"], live_adapter: ["Live broker adapter", "رابط بروکر واقعی"],
};

export function LiveGatePanel({ gate, approvals, onChange }: { gate: LiveGate | null; approvals: LiveApproval[]; onChange?: () => void }) {
  const { L, lang, fmtDate } = useI18n();
  const [req, setReq] = useState({ broker: "", account_ref: "", symbols: "XAUUSD" });
  const [phrase, setPhrase] = useState<Record<string, string>>({});
  if (!gate) return <p className="text-[12px] text-fg-3">{L("Gate not loaded.", "دروازه بارگذاری نشده است.")}</p>;
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try { await fn(); toast({ kind: "success", title: ok }); onChange?.(); } catch (e) { toast({ kind: "warn", title: L("Refused", "رد شد"), body: (e as Error).message }); }
  };
  const t = (v: string | null) => (v ? fmtDate(new Date(v)) : "—");
  return (
    <div className="grid gap-2 py-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[13px] font-semibold">{L("Live Safety Gate", "دروازه ایمنی معاملات واقعی")}</span>
        <Badge tone={gate.allowed ? "warn" : "pos"}>{gate.allowed ? "OPEN" : L("closed", "بسته")}</Badge>
        <Badge tone="neutral"><span dir="ltr">{gate.status}</span></Badge>
      </div>
      {gate.status === "LIVE_ADAPTER_NOT_INCLUDED" && <Notice tone="gold">{L("This build ships no live broker adapter. Even with every other check green, no real order can be sent.", "این نسخه رابط بروکر واقعی ندارد. حتی اگر همه شرط‌های دیگر برقرار باشد، هیچ سفارش واقعی ارسال نمی‌شود.")}</Notice>}
      <ul className="grid gap-1 text-[12.5px]" aria-label={L("Gate checks", "شرط‌های دروازه")}>
        {gate.checks.map((c) => (
          <li key={c.id} className="flex items-start justify-between gap-2 rounded-lg bg-surface-2 px-3 py-1.5">
            <span>{(LABELS[c.id] ?? [c.id, c.id])[lang === "fa" ? 1 : 0]}<span className="block text-[11.5px] text-fg-3" dir="ltr">{c.detail}</span></span>
            <Badge tone={c.ok ? "pos" : "neg"}>{c.ok ? L("pass", "برقرار") : L("fail", "برقرار نیست")}</Badge>
          </li>))}
      </ul>
      <div className="mt-2 text-[13px] font-semibold">{L("Owner approvals", "تأییدهای مالک")}</div>
      {approvals.length === 0 && <p className="text-[12px] text-fg-3">{L("No approval requested.", "تأییدی درخواست نشده است.")}</p>}
      <ul className="grid gap-1 text-[12.5px]">{approvals.map((a) => (
        <li key={a.id} className="grid gap-1 rounded-lg bg-surface-2 px-3 py-2">
          <div className="flex flex-wrap items-center justify-between gap-2"><span dir="ltr">{a.broker} · {a.account_ref} · {a.symbols.join(", ")}</span>
            <Badge tone={a.status === "APPROVED" ? "warn" : a.status === "REVOKED" ? "neutral" : "gold"}>{a.status}</Badge></div>
          <div className="text-[11.5px] text-fg-3">{L("Requested", "درخواست")}: {t(a.requested_at)} · {L("Expires", "انقضا")}: {t(a.expires_at)}{a.revoke_reason ? ` · ${a.revoke_reason}` : ""}</div>
          {a.status === "PENDING" && <div className="flex flex-wrap items-end gap-2">
            <Field label={L(`Type "${a.phrase}"`, `«${a.phrase}» را تایپ کنید`)}>{(id) => <input id={id} dir="ltr" className={`${inputCls} w-[300px]`} value={phrase[a.id] ?? ""} onChange={(e) => setPhrase({ ...phrase, [a.id]: e.target.value })} />}</Field>
            <Button size="sm" variant="danger" disabledReason={(phrase[a.id] ?? "") !== a.phrase ? L("Type the phrase exactly", "عبارت را دقیق تایپ کنید") : undefined}
              onClick={() => act(() => apiPost(`/live/approvals/${a.id}/approve`, { phrase: phrase[a.id] }), L("Approved (gate still closed in this build)", "تأیید شد (دروازه در این نسخه همچنان بسته است)"))}>{L("Approve", "تأیید")}</Button></div>}
          {a.status !== "REVOKED" && <div><Button size="sm" onClick={() => act(() => apiPost(`/live/approvals/${a.id}/revoke`, { reason: "revoked by owner" }), L("Revoked", "لغو شد"))}>{L("Revoke", "لغو")}</Button></div>}
        </li>))}</ul>
      <div className="mt-1 grid gap-2 sm:grid-cols-4">
        <input aria-label="broker" placeholder={L("broker", "بروکر")} className={inputCls} value={req.broker} onChange={(e) => setReq({ ...req, broker: e.target.value })} />
        <input aria-label="account" placeholder={L("account number", "شماره حساب")} dir="ltr" className={inputCls} value={req.account_ref} onChange={(e) => setReq({ ...req, account_ref: e.target.value })} />
        <input aria-label="symbols" placeholder="XAUUSD" dir="ltr" className={inputCls} value={req.symbols} onChange={(e) => setReq({ ...req, symbols: e.target.value })} />
        <Button size="sm" disabledReason={!req.broker || !req.account_ref || !req.symbols ? L("Broker, account and symbols", "بروکر، حساب و نمادها") : undefined}
          onClick={() => act(() => apiPost("/live/approvals", { broker: req.broker, account_ref: req.account_ref, symbols: req.symbols.split(",").map((s) => s.trim()).filter(Boolean) }), L("Approval requested", "درخواست تأیید ثبت شد"))}>{L("Request approval", "درخواست تأیید")}</Button>
      </div>
    </div>
  );
}

export function LiveGateSection({ on }: { on: boolean }) {
  const gate = useApi<LiveGate>(on ? "/live/gate" : null);
  const appr = useApi<LiveApproval[]>(on ? "/live/approvals" : null);
  return <LiveGatePanel gate={gate.data} approvals={appr.data ?? []} onChange={() => { gate.reload(); appr.reload(); }} />;
}
