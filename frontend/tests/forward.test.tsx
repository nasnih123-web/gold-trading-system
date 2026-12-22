import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { CompareView, ForwardReportView, type ForwardReport } from "@/features/ForwardTest";

const report: ForwardReport = {
  run: { id: "r1", name: "EMA replay", mode: "REPLAY", status: "COMPLETED", label: "REPLAY", strategy_version: 1, strategy_definition_sha256: "a".repeat(64),
    symbol: "XAUUSD", timeframe: "H1", data_source: "REPLAY of dataset d1", data_class: "DEMO", config_sha256: "b".repeat(64), engine_version: "forward-engine/1.0.0",
    initial_equity: "10000", cursor_bar_time: null, decisions: 600, chain_sha256: "c".repeat(64), last_error: null, account_id: "a1" },
  metrics: { trade_count: 5, win_rate: 0.4, profit_factor: 2.4, expectancy: "35.00", net_profit: "175.00", average_win: "150.00", average_loss: "-41.67",
    max_drawdown_amount: "75.00", max_drawdown: 0.0073, sharpe_per_trade: 0.31, sortino_per_trade: 0.9, ratio_method: "per trade", exposure: 0.5,
    max_consecutive_losses: 2, average_slippage: "0.10000", total_commission: "35.00", total_swap: "-5.00", total_spread_cost: "15.00", total_costs: "55.00",
    final_equity: "10175.00", warnings: ["Only 5 closed trades (< 30): the figures are anecdotal, not evidence.", "REPLAY: decisions were made on a stored historical dataset, not on live market data."] },
  trades: [{ id: "t1", side: "BUY", volume: "0.1", status: "CLOSED", entry_time: "2026-01-05T10:00:00+00:00", entry_price: "2650.2", entry_spread: "0.3", entry_slippage: "0.05",
    exit_time: "2026-01-05T12:00:00+00:00", exit_price: "2660", exit_reason: "TAKE_PROFIT", commission: "0.7", swap: "0", net_pnl: "97.30" }],
  open_trades: 0, result_sha256: "d".repeat(64), chain: { valid: true, broken_at_seq: null, decisions: 600 },
};
const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("Forward testing page", () => {
  it("labels replay and data class, shows metrics, low-sample warning and traceability", () => {
    wrap(<ForwardReportView r={report} />);
    expect(screen.getByText("REPLAY — historical, not live")).toBeInTheDocument();
    expect(screen.getByText("DEMO")).toBeInTheDocument();
    expect(screen.getByText(/anecdotal, not evidence/)).toBeInTheDocument();
    expect(screen.getByText("40.00%")).toBeInTheDocument();
    expect(screen.getByText("2.40")).toBeInTheDocument();
    expect(screen.getByText("Record chain intact")).toBeInTheDocument();
    expect(screen.getByText(/result_sha256 d{64}/)).toBeInTheDocument();
    expect(screen.getByText("97.30")).toBeInTheDocument();
  });
  it("renders in Persian and flags a broken record chain", () => {
    wrap(<ForwardReportView r={{ ...report, chain: { valid: false, broken_at_seq: 10, decisions: 600 } }} />, "fa");
    expect(screen.getByText("بازپخش — تاریخی، نه زنده")).toBeInTheDocument();
    expect(screen.getByText("زنجیره در #10 شکسته")).toBeInTheDocument();
  });
  it("shows forward and backtest side by side, never merged", () => {
    wrap(<CompareView c={{ rows: [{ metric: "win_rate", forward: 0.4, backtest: 0.5, difference: "-0.1000" }], warnings: ["Data classes differ"], note: "",
      forward: { mode: "REPLAY", data_class: "DEMO" }, backtest: { id: "b1", data_class: "DEMO" } }} />);
    expect(screen.getByText("Forward (REPLAY)")).toBeInTheDocument();
    expect(screen.getByText("Backtest (DEMO)")).toBeInTheDocument();
    expect(screen.getByText("-0.1000")).toBeInTheDocument();
    expect(screen.getByText(/never merged/)).toBeInTheDocument();
  });
});
