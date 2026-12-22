import { useState } from "react";
import { useI18n } from "@/i18n";
import { Badge, Button, Field, Notice, inputCls } from "@/design-system/ui";
import { toast } from "@/design-system/toast";
import { useApi } from "@/hooks/useApi";
import { apiDelete, apiPost } from "@/services/api";

/** Increment 9: the signed-in user's sessions (devices), password change and TOTP MFA. Web panel / cloud mode. */
export interface SessionRow { id: string; created_at: string; last_seen_at: string | null; expires_at: string; ip: string | null;
  user_agent: string | null; mfa: boolean; state: string; revoke_reason: string | null; current: boolean }

export function SessionsPanel({ sessions, mode, mfaEnabled, onChange }: { sessions: SessionRow[]; mode: string; mfaEnabled: boolean; onChange?: () => void }) {
  const { L, fmtDate } = useI18n();
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [enrol, setEnrol] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [code, setCode] = useState("");
  const [off, setOff] = useState({ password: "", code: "" });
  const act = async (fn: () => Promise<unknown>, ok: string) => {
    try { await fn(); toast({ kind: "success", title: ok }); onChange?.(); return true; } catch (e) { toast({ kind: "warn", title: L("Refused", "رد شد"), body: (e as Error).message }); return false; }
  };
  const t = (v: string | null) => (v ? fmtDate(new Date(v)) : "—");
  const active = sessions.filter((s) => s.state === "ACTIVE");
  return (
    <div className="grid gap-2 py-3">
      <div className="text-[13px] font-semibold">{L("Sessions and devices", "نشست‌ها و دستگاه‌ها")}</div>
      {mode !== "users" && <Notice>{L("Desktop mode signs in with a per-launch token; sessions, passwords and MFA apply to the web panel (users mode).", "حالت دسکتاپ با توکن هر اجرا وارد می‌شود؛ نشست، رمز و MFA مربوط به پنل وب (حالت کاربران) است.")}</Notice>}
      {active.length === 0 && <p className="text-[12px] text-fg-3">{L("No active sessions.", "نشست فعالی نیست.")}</p>}
      <ul className="grid gap-1 text-[12.5px]" aria-label={L("Sessions", "نشست‌ها")}>{active.map((s) => (
        <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-2 px-3 py-1.5">
          <span><span dir="ltr">{s.user_agent ?? L("unknown device", "دستگاه نامشخص")} · {s.ip ?? "—"}</span>
            <span className="block text-[11.5px] text-fg-3">{L("Last active", "آخرین فعالیت")}: {t(s.last_seen_at)} · {L("Expires", "انقضا")}: {t(s.expires_at)}</span></span>
          <span className="flex items-center gap-1">{s.current && <Badge tone="teal">{L("this device", "این دستگاه")}</Badge>}{s.mfa && <Badge tone="pos">MFA</Badge>}
            {!s.current && <Button size="sm" onClick={() => act(() => apiDelete(`/auth/sessions/${s.id}`), L("Session revoked", "نشست لغو شد"))}>{L("Revoke", "لغو")}</Button>}</span>
        </li>))}</ul>
      {active.length > 1 && <div><Button size="sm" onClick={() => act(() => apiPost("/auth/sessions/revoke-others", {}), L("Other sessions revoked", "نشست‌های دیگر لغو شد"))}>{L("Sign out other devices", "خروج از دستگاه‌های دیگر")}</Button></div>}

      <div className="mt-2 text-[13px] font-semibold">{L("Change password", "تغییر رمز")}</div>
      <div className="grid gap-2 sm:grid-cols-3">
        <input aria-label="current password" type="password" autoComplete="current-password" placeholder={L("current password", "رمز فعلی")} className={inputCls} value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} />
        <input aria-label="new password" type="password" autoComplete="new-password" placeholder={L("new password (10+)", "رمز جدید (۱۰+)")} className={inputCls} value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
        <Button size="sm" disabledReason={!pw.current_password || pw.new_password.length < 10 ? L("Current password and a 10+ character new one", "رمز فعلی و رمز جدید ۱۰+ کاراکتری") : undefined}
          onClick={async () => { if (await act(() => apiPost("/auth/password", pw), L("Password changed; other sessions signed out", "رمز تغییر کرد؛ نشست‌های دیگر خارج شدند"))) setPw({ current_password: "", new_password: "" }); }}>{L("Change password", "تغییر رمز")}</Button>
      </div>

      <div className="mt-2 flex items-center gap-2 text-[13px] font-semibold">{L("Two-factor authentication (TOTP)", "احراز هویت دومرحله‌ای (TOTP)")}<Badge tone={mfaEnabled ? "pos" : "neutral"}>{mfaEnabled ? L("on", "فعال") : L("off", "غیرفعال")}</Badge></div>
      {!mfaEnabled && !enrol && <div><Button size="sm" onClick={async () => { try { setEnrol(await apiPost<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup", {})); } catch (e) { toast({ kind: "warn", title: L("Not available", "در دسترس نیست"), body: (e as Error).message }); } }}>{L("Set up authenticator app", "راه‌اندازی برنامه احراز هویت")}</Button></div>}
      {!mfaEnabled && enrol && <div className="grid gap-2">
        <p className="text-[12px] text-fg-3">{L("Add this key to your authenticator app (shown once), then enter the 6-digit code.", "این کلید را به برنامه احراز هویت اضافه کنید (فقط یک بار نمایش داده می‌شود)، سپس کد ۶ رقمی را وارد کنید.")}</p>
        <code dir="ltr" className="break-all rounded-lg bg-surface-2 px-3 py-2 text-[12px]">{enrol.secret}</code>
        <code dir="ltr" className="break-all text-[11px] text-fg-3">{enrol.otpauth_uri}</code>
        <div className="flex flex-wrap items-end gap-2"><Field label={L("Code", "کد")}>{(id) => <input id={id} dir="ltr" inputMode="numeric" autoComplete="one-time-code" className={`${inputCls} w-[140px]`} value={code} onChange={(e) => setCode(e.target.value)} />}</Field>
          <Button size="sm" variant="primary" disabledReason={code.length !== 6 ? L("6 digits", "۶ رقم") : undefined} onClick={async () => { if (await act(() => apiPost("/auth/mfa/enable", { code }), L("MFA enabled", "MFA فعال شد"))) { setEnrol(null); setCode(""); } }}>{L("Enable", "فعال‌سازی")}</Button></div>
      </div>}
      {mfaEnabled && <div className="grid gap-2 sm:grid-cols-3">
        <input aria-label="password" type="password" placeholder={L("password", "رمز")} className={inputCls} value={off.password} onChange={(e) => setOff({ ...off, password: e.target.value })} />
        <input aria-label="code" dir="ltr" inputMode="numeric" placeholder={L("6-digit code", "کد ۶ رقمی")} className={inputCls} value={off.code} onChange={(e) => setOff({ ...off, code: e.target.value })} />
        <Button size="sm" disabledReason={!off.password || off.code.length !== 6 ? L("Password and code", "رمز و کد") : undefined} onClick={() => act(() => apiPost("/auth/mfa/disable", off), L("MFA disabled", "MFA غیرفعال شد"))}>{L("Disable MFA", "غیرفعال‌سازی MFA")}</Button>
      </div>}
    </div>
  );
}

export function SessionsSection({ on, mode }: { on: boolean; mode: string }) {
  const sessions = useApi<SessionRow[]>(on ? "/auth/sessions" : null);
  const me = useApi<{ mfa_enabled?: boolean }>(on ? "/auth/me" : null);
  return <SessionsPanel sessions={sessions.data ?? []} mode={mode} mfaEnabled={!!me.data?.mfa_enabled} onChange={() => { sessions.reload(); me.reload(); }} />;
}
