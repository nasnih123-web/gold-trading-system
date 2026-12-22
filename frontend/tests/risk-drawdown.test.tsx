import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { DrawdownPanelView, RESUME_PHRASE } from "@/features/RiskDrawdown";
import type { DrawdownStateRow } from "@/services/api";

const base: DrawdownStateRow = {
  account_id: "a1", alias: "Paper USD",
  equity: { status: "VALID", currency: "USD", balance: "999.65", equity: "896.65", unrealized_pnl: "-103", used_margin: "264.02", free_margin: "632.63", as_of: "2026-12-22T06:00:00+00:00", problems: [], open_positions: 1 },
  drawdown: { initialized: true, halted: true, high_water_mark: "1000", drawdown_pct: { OVERALL: "10.34", DAILY: "10.34", WEEKLY: "10.34" }, halt_policy: "OVERALL",
    halt_reason: "OVERALL drawdown 10.34% >= limit 10%", halt_drawdown_pct: "10.34", halted_at: "2026-12-22T06:00:00+00:00" },
  limits: { OVERALL: "10", DAILY: null, WEEKLY: null },
};
const wrap = (ui: React.ReactNode) => render(<PrefsProvider initial={{ lang: "en" }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("Risk page drawdown panel", () => {
  it("shows a halted account with reason, drawdown vs limit and gated resume", async () => {
    const onResume = vi.fn();
    wrap(<DrawdownPanelView rows={[base]} onResume={onResume} />);
    expect(screen.getByText("HALTED")).toBeInTheDocument();
    expect(screen.getByText(/OVERALL drawdown 10.34% >= limit 10%/)).toBeInTheDocument();
    expect(screen.getAllByText("10.34%").length).toBe(3);
    expect(screen.getByText("10%")).toBeInTheDocument();
    const btn = screen.getByRole("button", { name: /Resume trading/ });
    await userEvent.click(btn);
    expect(onResume).not.toHaveBeenCalled(); // phrase not typed yet
    await userEvent.type(screen.getByRole("textbox", { name: "Resume phrase" }), RESUME_PHRASE);
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: /Resume trading/ }));
    expect(onResume).toHaveBeenCalledWith({ account_id: "a1", phrase: RESUME_PHRASE, reset_high_water_mark: true, note: null });
  });

  it("never shows a fabricated equity when quotes are stale", () => {
    const row: DrawdownStateRow = { ...base, equity: { ...base.equity, status: "UNVERIFIED", equity: null, free_margin: null, problems: ["XAUUSD: quote is 600s old (limit 300s)"] },
      drawdown: { ...base.drawdown, halted: false, drawdown_pct: null } };
    wrap(<DrawdownPanelView rows={[row]} onResume={() => undefined} />);
    expect(screen.getByText("Equity UNVERIFIED")).toBeInTheDocument();
    expect(screen.getByText(/quote is 600s old/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Resume trading/ })).not.toBeInTheDocument();
    expect(screen.getByText("Trading allowed")).toBeInTheDocument();
  });

  it("flags equity derived from DEMO quotes as DEMO provenance (review N7)", () => {
    const row: DrawdownStateRow = { ...base, equity: { ...base.equity, provenance: "DEMO", demo_derived: true, price_sources: ["DEMO"] } };
    wrap(<DrawdownPanelView rows={[row]} onResume={() => undefined} />);
    expect(screen.getByText("Demo data — not real")).toBeInTheDocument();
  });

  it("shows no DEMO badge for equity priced from non-DEMO quotes", () => {
    wrap(<DrawdownPanelView rows={[{ ...base, equity: { ...base.equity, provenance: "MANUAL", demo_derived: false } }]} onResume={() => undefined} />);
    expect(screen.queryByText("Demo data — not real")).not.toBeInTheDocument();
  });
});
