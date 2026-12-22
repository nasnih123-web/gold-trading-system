import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { SessionsPanel, type SessionRow } from "@/features/SecuritySessions";
import { SignInForm } from "@/features/SignIn";

// Shape of GET /auth/sessions (Increment 9). FIXTURE values.
const rows: SessionRow[] = [
  { id: "s1", created_at: "2026-12-22T09:00:00+00:00", last_seen_at: "2026-12-22T09:30:00+00:00", expires_at: "2026-12-22T21:00:00+00:00", ip: "203.0.113.5", user_agent: "Firefox", mfa: true, state: "ACTIVE", revoke_reason: null, current: true },
  { id: "s2", created_at: "2026-12-22T08:00:00+00:00", last_seen_at: null, expires_at: "2026-12-22T20:00:00+00:00", ip: "198.51.100.7", user_agent: "Edge", mfa: false, state: "ACTIVE", revoke_reason: null, current: false },
  { id: "s3", created_at: "2026-12-21T08:00:00+00:00", last_seen_at: null, expires_at: "2026-12-21T20:00:00+00:00", ip: null, user_agent: null, mfa: false, state: "REVOKED", revoke_reason: "LOGOUT", current: false }];
const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("Sessions and security panel", () => {
  it("lists active sessions, marks this device and offers revoke / sign out others", () => {
    wrap(<SessionsPanel sessions={rows} mode="users" mfaEnabled={false} />);
    expect(screen.getByText(/Firefox · 203.0.113.5/)).toBeInTheDocument();
    expect(screen.getByText("this device")).toBeInTheDocument();
    expect(screen.queryByText(/198.51.100.7/)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Revoke" })).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Sign out other devices" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Set up authenticator app" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Change password" })[0]).toBeDisabled();
  });
  it("explains token mode and shows MFA on (fa)", () => {
    wrap(<SessionsPanel sessions={[]} mode="token" mfaEnabled={true} />, "fa");
    expect(screen.getByText(/حالت دسکتاپ با توکن/)).toBeInTheDocument();
    expect(screen.getByText("فعال")).toBeInTheDocument();
  });
});

describe("Sign-in form", () => {
  it("asks for the authenticator code when the server answers MFA_REQUIRED", async () => {
    const calls: unknown[] = [];
    vi.stubGlobal("fetch", vi.fn(async (_u: string, init?: RequestInit) => {
      calls.push(JSON.parse(String(init?.body ?? "{}")));
      return calls.length === 1
        ? new Response(JSON.stringify({ detail: { code: "MFA_REQUIRED", message: "Enter the code" } }), { status: 401 })
        : new Response(JSON.stringify({ token: "tok" }), { status: 200 });
    }));
    const done = vi.fn();
    wrap(<SignInForm onSignedIn={done} />);
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@example.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "correct horse battery" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(screen.getByLabelText("Authenticator code")).toBeInTheDocument());
    fireEvent.change(screen.getByLabelText("Authenticator code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(done).toHaveBeenCalledWith("tok"));
    expect(calls[1]).toMatchObject({ email: "a@example.com", totp: "123456" });
    vi.unstubAllGlobals();
  });
});
