import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { DrawingPanel, DrawingToolbar } from "@/features/chart/DrawingPanel";
import { applyClick, barIndex, drawingSeries, fibLevels, smcSeries, translate, type Drawing, type SmcResult } from "@/features/chart/drawings";

const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);
const iso = (h: number) => new Date(Date.UTC(2026, 0, 5, h)).toISOString();
const bars = Array.from({ length: 10 }, (_, i) => iso(i));
const cats = bars.map((t) => t.slice(0, 16).replace("T", " "));
const dr = (over: Partial<Drawing>): Drawing => ({ id: "d1", symbol: "XAUUSD", timeframe: "H1", kind: "trend_line", points: [{ t: iso(1), p: 2000 }, { t: iso(3), p: 2010 }],
  style: { color: "#22aa88", width: 2, dash: "solid" }, text: null, visible: true, revision: 1, account_id: null, ...over });

describe("chart drawing interaction (state machine)", () => {
  it("collects the anchors each tool needs and keeps only the coordinates it uses", () => {
    let s = { tool: "trend_line" as const, pending: [] as { t: string | null; p: number | null }[] };
    let r = applyClick(s, { t: iso(1), p: 1 });
    expect(r.complete).toBeNull(); s = r.state as typeof s;
    r = applyClick(s, { t: iso(2), p: 2 });
    expect(r.complete).toEqual([{ t: iso(1), p: 1 }, { t: iso(2), p: 2 }]);
    expect(r.state.pending).toEqual([]);
    expect(applyClick({ tool: "horizontal_line", pending: [] }, { t: iso(1), p: 5 }).complete).toEqual([{ t: null, p: 5 }]);
    expect(applyClick({ tool: "vertical_line", pending: [] }, { t: iso(1), p: 5 }).complete).toEqual([{ t: iso(1), p: null }]);
    const fe1 = applyClick({ tool: "fib_extension", pending: [] }, { t: iso(1), p: 1 });
    const fe2 = applyClick(fe1.state, { t: iso(2), p: 2 });
    expect(fe2.complete).toBeNull();
    expect(applyClick(fe2.state, { t: iso(3), p: 1.5 }).complete).toHaveLength(3);
    expect(applyClick({ tool: null, pending: [] }, { t: iso(1), p: 1 }).complete).toBeNull();
  });
  it("moves a drawing by its first anchor and computes Fibonacci levels", () => {
    expect(translate([{ t: iso(1), p: 2000 }, { t: iso(3), p: 2010 }], { t: iso(2), p: 2005 })).toEqual([{ t: iso(2), p: 2005 }, { t: iso(4), p: 2015 }]);
    expect(translate([{ t: null, p: 10 }], { t: null, p: 12 })).toEqual([{ t: null, p: 12 }]);
    const r = fibLevels("fib_retracement", [{ t: null, p: 100 }, { t: null, p: 200 }]);
    expect(r.find((l) => l.ratio === 0.5)?.price).toBe(150);
    expect(r[0].price).toBe(200);
    expect(fibLevels("fib_extension", [{ t: null, p: 100 }, { t: null, p: 200 }, { t: null, p: 150 }]).find((l) => l.ratio === 1)?.price).toBe(250);
  });
  it("snaps anchor times to plotted bars and renders every kind, skipping hidden drawings", () => {
    const ts = bars.map((t) => Date.parse(t));
    expect(barIndex(ts, iso(3))).toBe(3);
    expect(barIndex(ts, new Date(Date.UTC(2026, 0, 5, 3, 30)).toISOString())).toBe(4);
    expect(barIndex(ts, iso(40))).toBe(-1);
    const all: Drawing[] = [dr({}), dr({ id: "h", kind: "horizontal_line", points: [{ t: null, p: 2001 }] }), dr({ id: "v", kind: "vertical_line", points: [{ t: iso(2), p: null }] }),
      dr({ id: "r", kind: "ray" }), dr({ id: "rect", kind: "rectangle" }), dr({ id: "fr", kind: "fib_retracement" }),
      dr({ id: "fe", kind: "fib_extension", points: [{ t: iso(1), p: 1 }, { t: iso(2), p: 2 }, { t: iso(3), p: 1.5 }] }), dr({ id: "t", kind: "text", points: [{ t: iso(1), p: 1 }], text: "hi" }),
      dr({ id: "pl", kind: "price_label", points: [{ t: null, p: 2002 }] }), dr({ id: "sr", kind: "sr_zone", points: [{ t: null, p: 1990 }, { t: null, p: 1995 }] }),
      dr({ id: "hidden", kind: "horizontal_line", points: [{ t: null, p: 1 }], visible: false })];
    const s = drawingSeries(all, bars, cats);
    expect(s.map((x) => x.id)).toEqual(["drawing-d1", "drawing-h", "drawing-v", "drawing-r", "drawing-rect", "drawing-fr", "drawing-fe", "drawing-t", "drawing-pl", "drawing-sr"]);
    const ray = s.find((x) => x.id === "drawing-r") as { data: unknown[][] };
    expect(ray.data).toHaveLength(3);
    expect(ray.data[2]).toEqual([cats[9], 2040]); // extended to the last bar along the slope (5 per bar)
    expect((s.find((x) => x.id === "drawing-fr") as { markLine: { data: unknown[] } }).markLine.data).toHaveLength(7);
  });
  it("draws SMC overlays by time only for enabled toggles", () => {
    const r: SmcResult = { heuristic: true, disclaimer: "x", timeframe: "H1", bars_used: 10, data_class: "FIXTURE",
      fvg: [{ kind: "fvg", direction: "bullish", index: 2, time: iso(2), confirmed_index: 3, confirmed_at: iso(3), top: 5, bottom: 4, state: { status: "UNFILLED" } }],
      structure: [{ kind: "bos", direction: "bullish", index: 1, time: iso(1), confirmed_index: 4, confirmed_at: iso(4), level: 3, state: {} }] };
    const off = { structure: false, swings: false, fvg: false, order_blocks: false, equal_levels: false, sweeps: false, premium_discount: false, sessions: false };
    const c = { pos: "#0f0", neg: "#f00", warn: "#fa0", teal: "#0aa", gold: "#da4" };
    expect(smcSeries(r, off, bars, cats, c)).toEqual([]);
    const on = smcSeries(r, { ...off, fvg: true, structure: true }, bars, cats, c);
    expect(on.map((x) => x.id)).toEqual(["smc-FVG", "smc-structure"]);
  });
});

describe("drawing panel + toolbar", () => {
  it("selects a tool, shows progress, edits style / visibility / price and deletes", () => {
    const onTool = vi.fn();
    const { rerender } = wrap(<DrawingToolbar tool={null} pending={0} onTool={onTool} />);
    fireEvent.click(screen.getByRole("button", { name: "Fib retracement" }));
    expect(onTool).toHaveBeenCalledWith("fib_retracement");
    rerender(<PrefsProvider initial={{ lang: "en" }}><I18nProvider><DrawingToolbar tool="fib_retracement" pending={1} onTool={onTool} /></I18nProvider></PrefsProvider>);
    expect(screen.getByText("Click the chart: point 2 of 2")).toBeInTheDocument();
    const onChange = vi.fn(), onDelete = vi.fn(), onMove = vi.fn();
    const d = dr({});
    wrap(<DrawingPanel drawings={[d]} moving={null} onChange={onChange} onDelete={onDelete} onMove={onMove} />);
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(onChange).toHaveBeenLastCalledWith(d, { visible: false });
    fireEvent.change(screen.getByLabelText("Width"), { target: { value: "4" } });
    expect(onChange).toHaveBeenLastCalledWith(d, { style: { ...d.style, width: 4 } });
    fireEvent.change(screen.getByLabelText("Colour"), { target: { value: "#ff0000" } });
    expect(onChange).toHaveBeenLastCalledWith(d, { style: { ...d.style, color: "#ff0000" } });
    const p1 = screen.getByLabelText("Price 1");
    fireEvent.change(p1, { target: { value: "2003.5" } }); fireEvent.blur(p1);
    expect(onChange).toHaveBeenLastCalledWith(d, { points: [{ t: d.points[0].t, p: 2003.5 }, d.points[1]] });
    fireEvent.click(screen.getByRole("button", { name: "Move" }));
    expect(onMove).toHaveBeenCalledWith(d);
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalledWith(d);
  });
  it("renders Persian labels", () => {
    wrap(<DrawingPanel drawings={[]} moving={null} onChange={() => {}} onDelete={() => {}} onMove={() => {}} />, "fa");
    expect(screen.getByText("ترسیمی برای این نماد و تایم‌فریم نیست.")).toBeInTheDocument();
  });
});
