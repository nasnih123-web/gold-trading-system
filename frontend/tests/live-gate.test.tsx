import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { LiveGatePanel, type LiveGate, type LiveApproval } from "@/features/LiveGate";

// Shape of GET /live/gate and /live/approvals (Increment 8). FIXTURE values.
const gate: LiveGate = { allowed: false, status: "LIVE_ADAPTER_NOT_INCLUDED", real_adapters: [], evaluated_at: "2026-12-22T09:00:00+00:00",
  failed: ["owner_approval", "live_adapter"], checks: [
    { id: "owner_approval", ok: false, detail: "no active owner approval" },
    { id: "emergency_stop", ok: true, detail: "emergency stop available, not engaged" },
    { id: "live_adapter", ok: false, detail: "LIVE_ADAPTER_NOT_INCLUDED: this build ships no broker-specific live adapter" }] };
const pending: LiveApproval = { id: "a1", broker: "Fixture Broker", account_ref: "5012345", symbols: ["XAUUSD"], status: "PENDING",
  requested_at: "2026-12-22T09:00:00+00:00", approved_at: null, expires_at: null, revoked_at: null, revoke_reason: null,
  phrase: "I APPROVE LIVE TRADING ON 5012345" };
const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("Live Safety Gate panel", () => {
  it("shows the closed gate, every check and the missing live adapter", () => {
    wrap(<LiveGatePanel gate={gate} approvals={[pending]} />);
    expect(screen.getByText("LIVE_ADAPTER_NOT_INCLUDED")).toBeInTheDocument();
    expect(screen.getByText("closed")).toBeInTheDocument();
    expect(screen.getByText("Owner approval")).toBeInTheDocument();
    expect(screen.getByText("Live broker adapter")).toBeInTheDocument();
    expect(screen.getAllByText("fail")).toHaveLength(2);
    expect(screen.getByText(/no real order can be sent/)).toBeInTheDocument();
    expect(screen.getByText("PENDING")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Approve/ })).toBeDisabled();
  });
  it("renders in Persian", () => {
    wrap(<LiveGatePanel gate={gate} approvals={[]} />, "fa");
    expect(screen.getByText("دروازه ایمنی معاملات واقعی")).toBeInTheDocument();
    expect(screen.getByText("تأییدی درخواست نشده است.")).toBeInTheDocument();
  });
});
