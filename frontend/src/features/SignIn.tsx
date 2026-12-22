import { useEffect, useState, type ReactNode } from "react";
import { useI18n } from "@/i18n";
import { Button, Field, Notice, inputCls } from "@/design-system/ui";
import { ApiError, apiGet, apiPost, SESSION_KEY } from "@/services/api";

/** Increment 9: sign-in for web panel / cloud mode (GTS_AUTH_MODE=users), with the TOTP step when MFA is on.
 * The desktop app (token mode) never shows it. The API itself fails closed; this gate only decides what to render. */
export function SignInForm({ onSignedIn }: { onSignedIn: (token: string) => void }) {
  const { L } = useI18n();
  const [f, setF] = useState({ email: "", password: "", totp: "" });
  const [needCode, setNeedCode] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await apiPost<{ token: string }>("/auth/login", { email: f.email, password: f.password, ...(needCode ? { totp: f.totp } : {}) });
      onSignedIn(r.token);
    } catch (e) {
      const m = (e as Error).message;
      if (m.startsWith("MFA_REQUIRED")) { setNeedCode(true); setErr(null); }
      else setErr(e instanceof ApiError && e.status === 429 ? L("Too many attempts. Wait a few minutes.", "تلاش بیش از حد. چند دقیقه صبر کنید.") : m.startsWith("MFA_INVALID") ? L("Wrong or already used code.", "کد اشتباه یا تکراری است.") : L("Wrong email or password.", "ایمیل یا رمز اشتباه است."));
    } finally { setBusy(false); }
  };
  return (
    <div className="mx-auto mt-24 grid w-full max-w-[380px] gap-3 rounded-2xl bg-surface-1 p-6">
      <h1 className="text-[18px] font-semibold">{L("Sign in", "ورود")}</h1>
      <Field label={L("Email", "ایمیل")}>{(id) => <input id={id} dir="ltr" autoComplete="username" className={inputCls} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />}</Field>
      <Field label={L("Password", "رمز")}>{(id) => <input id={id} type="password" autoComplete="current-password" className={inputCls} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />}</Field>
      {needCode && <Field label={L("Authenticator code", "کد برنامه احراز هویت")}>{(id) => <input id={id} dir="ltr" inputMode="numeric" autoComplete="one-time-code" className={inputCls} value={f.totp} onChange={(e) => setF({ ...f, totp: e.target.value })} />}</Field>}
      {err && <Notice tone="neg">{err}</Notice>}
      <Button variant="primary" disabledReason={!f.email || !f.password || (needCode && f.totp.length !== 6) ? L("Fill in the form", "فرم را کامل کنید") : busy ? "…" : undefined} onClick={submit}>{L("Sign in", "ورود")}</Button>
    </div>
  );
}

export function SignInGate({ children }: { children: ReactNode }) {
  const [state, setState] = useState<"checking" | "open" | "signin">("checking");
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const st = await apiGet<{ login_required: boolean }>("/auth/status");
        if (!st.login_required) { if (alive) setState("open"); return; }
        if (!sessionStorage.getItem(SESSION_KEY)) { if (alive) setState("signin"); return; }
        try { await apiGet("/auth/me"); if (alive) setState("open"); }
        catch (e) { if (e instanceof ApiError && e.status === 401) { sessionStorage.removeItem(SESSION_KEY); if (alive) setState("signin"); } else if (alive) setState("open"); }
      } catch { if (alive) setState("open"); } // backend unreachable: the shell shows its offline state (API fails closed)
    })();
    return () => { alive = false; };
  }, []);
  if (state === "signin") return <SignInForm onSignedIn={(t) => { sessionStorage.setItem(SESSION_KEY, t); setState("open"); location.reload(); }} />;
  return <>{children}</>;
}
