import { describe, expect, it } from "vitest";
import { toDefinition } from "@/features/RulesForm";

describe("Rule Builder → StrategyDefinition", () => {
  const inds = [{ key: "fast", type: "ema" as const, period: "20", source: "close" as const }, { key: " ", type: "sma" as const, period: "5", source: "close" as const }];
  it("maps numbers to constants and names to series, drops blank indicators", () => {
    const d = toDefinition(inds, [{ left: "fast", op: "gt", right: "2650.5" }], [], "all", { type: "atr", value: "2", period: "14" }, { type: "r_multiple", value: "2" });
    expect(d.indicators).toEqual({ fast: { type: "ema", period: 20, source: "close" } });
    expect(d.entry_long).toEqual({ all: [{ op: "gt", left: "fast", right: 2650.5 }] });
    expect(d.entry_short).toBeUndefined();
    expect(d.stop_loss).toEqual({ type: "atr", value: 2, period: 14 });
  });
  it("omits take-profit when none and the ATR period for non-ATR stops", () => {
    const d = toDefinition(inds, [], [{ left: "close", op: "cross_below", right: "fast" }], "any", { type: "points", value: "5", period: "14" }, { type: "none", value: "" });
    expect(d.take_profit).toBeUndefined();
    expect(d.stop_loss).toEqual({ type: "points", value: 5 });
    expect(d.entry_short).toEqual({ any: [{ op: "cross_below", left: "close", right: "fast" }] });
  });
});
