import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { Mt5HealthPanel, type Mt5Health } from "@/features/Mt5Health";

// FIXTURE values (shape of GET /settings/mt5/health); not a real account.
const ok: Mt5Health = { status: "CONNECTED", read_only: true, validated_at: "2026-12-22T09:00:00+00:00", last_successful_sync: "2026-12-22T09:00:00+00:00",
  last_error: null, terminal: { connected: true, build: 4000, name: "Fixture Terminal", company: "Fixture Ltd" },
  account: { login_masked: "****345", server: "Fixture-Demo", currency: "USD", leverage: 100, trade_mode: "DEMO" }, reconnect_attempts: 0 };
const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("MT5 health panel", () => {
  it("shows a validated read-only connection with masked account and last sync", () => {
    wrap(<Mt5HealthPanel h={ok} />);
    expect(screen.getByText("CONNECTED")).toBeInTheDocument();
    expect(screen.getByText("read-only")).toBeInTheDocument();
    expect(screen.getByText(/\*\*\*\*345 · Fixture-Demo · USD · 1:100/)).toBeInTheDocument();
    expect(screen.getByText(/Last successful sync/)).toBeInTheDocument();
    expect(screen.queryByText(/5012345/)).not.toBeInTheDocument();
  });
  it("shows the error and that the last sync is from an earlier session (fa)", () => {
    wrap(<Mt5HealthPanel h={{ ...ok, status: "ERROR", account: null, terminal: null, last_successful_sync_source: "persisted",
      last_error: { code: "NO_ACCOUNT_INFO", message: "account_info() returned None", at: "2026-12-22T09:05:00+00:00" } }} />, "fa");
    expect(screen.getByText("ERROR")).toBeInTheDocument();
    expect(screen.getByText(/NO_ACCOUNT_INFO: account_info\(\) returned None/)).toBeInTheDocument();
    expect(screen.getByText(/پیش از این نشست/)).toBeInTheDocument();
  });
});
