import { describe, expect, it, beforeEach } from "vitest";
import { render, screen, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "@/app/App";

const ROUTES = ["/", "/markets", "/chart", "/desk", "/trades", "/strategies", "/builder", "/backtest", "/data", "/ai", "/accounts", "/funds", "/news", "/analytics", "/risk", "/notifications", "/health", "/settings"];

beforeEach(() => { localStorage.clear(); window.location.hash = "#/"; });

describe("app shell", () => {
  it("sets RTL for Persian and LTR for English", async () => {
    const { unmount } = render(<App initial={{ lang: "fa", onboarded: true }} />);
    await waitFor(() => expect(document.documentElement.dir).toBe("rtl"));
    unmount();
    render(<App initial={{ lang: "en", onboarded: true }} />);
    await waitFor(() => expect(document.documentElement.dir).toBe("ltr"));
  });

  it("applies theme to <html>", async () => {
    render(<App initial={{ theme: "light", onboarded: true }} />);
    await waitFor(() => expect(document.documentElement.dataset.theme).toBe("light"));
  });

  it.each(ROUTES)("renders route %s without crashing and with a heading", async (route) => {
    window.location.hash = `#${route}`;
    render(<App initial={{ lang: "en", onboarded: true }} />);
    await waitFor(() => expect(screen.getAllByRole("heading", { level: 1 }).length).toBeGreaterThan(0), { timeout: 4000 });
  });

  it("shows onboarding on first run and can be skipped", async () => {
    render(<App initial={{ lang: "en", onboarded: false }} />);
    expect(screen.getByRole("dialog", { name: "Onboarding" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Skip" }));
    expect(screen.queryByRole("dialog", { name: "Onboarding" })).not.toBeInTheDocument();
  });

  it("Ctrl+K opens the command palette, which offers no trading actions", async () => {
    render(<App initial={{ lang: "en", onboarded: true }} />);
    await act(async () => { await userEvent.keyboard("{Control>}k{/Control}"); });
    const dlg = await screen.findByRole("dialog", { name: "Command palette" });
    expect(dlg.textContent).not.toMatch(/\b(buy|sell|place order|close all)\b/i);
  });
});

describe("trading safety in the UI", () => {
  it("order button on Trading Desk is disabled with a reason", async () => {
    window.location.hash = "#/desk";
    render(<App initial={{ lang: "en", onboarded: true }} />);
    const btn = await screen.findByRole("button", { name: /BUY 0\.01 XAUUSD/ }, { timeout: 4000 });
    expect(btn).toBeDisabled();
    expect(btn.getAttribute("title")).toMatch(/offline|locked|paper/i);
  });

  it("backtest run is disabled and no metric is fabricated", async () => {
    window.location.hash = "#/backtest";
    render(<App initial={{ lang: "en", onboarded: true }} />);
    expect(await screen.findByRole("button", { name: /Run backtest/ }, { timeout: 4000 })).toBeDisabled();
    expect(screen.getByText("No backtest has been run")).toBeInTheDocument();
  });

  it("historical data import refuses to run offline and has no default data class", async () => {
    window.location.hash = "#/data";
    render(<App initial={{ lang: "en", onboarded: true }} />);
    const btn = await screen.findByRole("button", { name: /Validate & store/ }, { timeout: 4000 });
    expect(btn).toBeDisabled();
    for (const name of [/Test \/ fixture/, /Real market export/]) expect(screen.getByRole("radio", { name })).toHaveAttribute("aria-checked", "false");
  });

  it("risk limits are empty by default", async () => {
    window.location.hash = "#/risk";
    render(<App initial={{ lang: "en", onboarded: true }} />);
    const input = await screen.findByLabelText("Risk per trade (%)", {}, { timeout: 4000 });
    expect((input as HTMLInputElement).value).toBe("");
  });
});
