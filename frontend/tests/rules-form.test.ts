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

describe("Rule Builder ⇄ stored versions", () => {
  it("round-trips a stored definition (as the backend returns it) and keeps exit groups", async () => {
    const { fromDefinition, toDefinition } = await import("@/features/RulesForm");
    const stored = {
      schema_version: 1, indicators: { rsi: { type: "rsi", period: 14, source: "close" } },
      entry_long: { all: [{ op: "cross_above", left: "rsi", right: 30 }], any: [] }, entry_short: null,
      exit_long: { all: [], any: [{ op: "gt", left: "rsi", right: 65 }] }, exit_short: null,
      stop_loss: { type: "atr", value: 1.5, period: 14 }, take_profit: { type: "r_multiple", value: 1.5 },
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const f = fromDefinition(stored as any)!;
    expect(f.logic).toBe("all");
    const back: Record<string, unknown> = { ...toDefinition(f.inds, f.longC, f.shortC, f.logic, f.sl, f.tp), ...f.exits };
    expect(back.entry_long).toEqual({ all: [{ op: "cross_above", left: "rsi", right: 30 }] });
    expect(back.exit_long).toEqual(stored.exit_long);
    expect(back.stop_loss).toEqual({ type: "atr", value: 1.5, period: 14 });
  });
  it("refuses definitions that mix ALL and ANY entry groups", async () => {
    const { fromDefinition } = await import("@/features/RulesForm");
    const mixed = { entry_long: { all: [{ op: "gt", left: "close", right: 1 }] }, entry_short: { any: [{ op: "lt", left: "close", right: 1 }] }, stop_loss: { type: "points", value: 1 } };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    expect(fromDefinition(mixed as any)).toBeNull();
  });
});
