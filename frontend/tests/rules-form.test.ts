import { describe, expect, it } from "vitest";
import { emptyGroups, fromDefinition, toDefinition } from "@/features/RulesForm";

const SL = { type: "atr", value: "2", period: "14" };
describe("Rule Builder → StrategyDefinition", () => {
  const inds = [{ key: "fast", type: "ema" as const, period: "20", source: "close" as const }, { key: " ", type: "sma" as const, period: "5", source: "close" as const }];
  it("maps numbers to constants and names to series, drops blank indicators and empty groups", () => {
    const g = emptyGroups();
    g.entry_long.all = [{ left: "fast", op: "gt", right: "2650.5" }];
    const d = toDefinition(inds, g, SL, { type: "r_multiple", value: "2" });
    expect(d.indicators).toEqual({ fast: { type: "ema", period: 20, source: "close" } });
    expect(d.entry_long).toEqual({ all: [{ op: "gt", left: "fast", right: 2650.5 }] });
    expect(d.entry_short).toBeUndefined();
    expect(d.stop_loss).toEqual({ type: "atr", value: 2, period: 14 });
  });
  it("omits take-profit when none and the ATR period for non-ATR stops; writes trailing stop and time exit", () => {
    const g = emptyGroups();
    g.entry_short.any = [{ left: "close", op: "cross_below", right: "fast" }];
    const d = toDefinition(inds, g, { type: "points", value: "5", period: "14" }, { type: "none", value: "" }, { trailing: { type: "points", value: "3", period: "14" }, exitAfterBars: "12" });
    expect(d.take_profit).toBeUndefined();
    expect(d.stop_loss).toEqual({ type: "points", value: 5 });
    expect(d.entry_short).toEqual({ any: [{ op: "cross_below", left: "close", right: "fast" }] });
    expect(d.trailing_stop).toEqual({ type: "points", value: 3 });
    expect(d.exit_after_bars).toBe(12);
  });
});

describe("Rule Builder ⇄ stored versions (KNOWN_ISSUES #19)", () => {
  it("round-trips entry AND exit groups as the backend returns them", () => {
    const stored = {
      schema_version: 1, indicators: { rsi: { type: "rsi", period: 14, source: "close" } },
      entry_long: { all: [{ op: "cross_above", left: "rsi", right: 30 }], any: [] }, entry_short: null,
      exit_long: { all: [], any: [{ op: "gt", left: "rsi", right: 65 }] }, exit_short: null,
      stop_loss: { type: "atr", value: 1.5, period: 14 }, take_profit: { type: "r_multiple", value: 1.5 },
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const f = fromDefinition(stored as any);
    expect(f.groups.exit_long.any).toEqual([{ op: "gt", left: "rsi", right: "65" }]);
    f.groups.exit_long.any.push({ op: "lt", left: "close", right: "1900" }); // exit rules are now editable
    const back = toDefinition(f.inds, f.groups, f.sl, f.tp, f.extras);
    expect(back.entry_long).toEqual({ all: [{ op: "cross_above", left: "rsi", right: 30 }] });
    expect(back.exit_long).toEqual({ any: [{ op: "gt", left: "rsi", right: 65 }, { op: "lt", left: "close", right: 1900 }] });
    expect(back.stop_loss).toEqual({ type: "atr", value: 1.5, period: 14 });
  });
  it("loads definitions that mix ALL and ANY groups instead of refusing them", () => {
    const mixed = { entry_long: { all: [{ op: "gt", left: "close", right: 1 }], any: [{ op: "lt", left: "close", right: 5 }] }, entry_short: { any: [{ op: "lt", left: "close", right: 1 }] }, stop_loss: { type: "points", value: 1 } };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const f = fromDefinition(mixed as any);
    const back = toDefinition(f.inds, f.groups, f.sl, f.tp, f.extras);
    expect(back.entry_long).toEqual(mixed.entry_long);
    expect(back.entry_short).toEqual(mixed.entry_short);
  });
});
