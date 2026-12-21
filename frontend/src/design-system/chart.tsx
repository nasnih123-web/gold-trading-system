import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, CandlestickChart, LineChart, PieChart, ScatterChart, HeatmapChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TooltipComponent, VisualMapComponent, AxisPointerComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsCoreOption } from "echarts/core";
import { usePrefs } from "@/app/prefs";

echarts.use([BarChart, CandlestickChart, LineChart, PieChart, ScatterChart, HeatmapChart, DataZoomComponent, GridComponent, LegendComponent,
  MarkAreaComponent, MarkLineComponent, MarkPointComponent, TooltipComponent, VisualMapComponent, AxisPointerComponent, CanvasRenderer]);

export function cssVar(name: string) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }

export function chartTheme() {
  return {
    text: cssVar("--text-3"), grid: cssVar("--chart-grid"), gold: cssVar("--gold"), teal: cssVar("--teal"),
    pos: cssVar("--pos"), neg: cssVar("--neg"), warn: cssVar("--warn"), surface: cssVar("--surface-2"), fg: cssVar("--text"),
  };
}

export function baseAxis(c: ReturnType<typeof chartTheme>) {
  return {
    axisLine: { lineStyle: { color: c.grid } }, axisTick: { show: false },
    axisLabel: { color: c.text, fontSize: 11, fontFamily: "Inter" }, splitLine: { lineStyle: { color: c.grid } },
  };
}

/** ECharts canvas. Kept on an opaque surface (never under glass) for legibility; see LIQUID_GLASS_INTEGRATION.md. */
export function EChart({ option, height = 260, ariaLabel }: { option: (c: ReturnType<typeof chartTheme>) => EChartsCoreOption; height?: number | string; ariaLabel: string }) {
  const el = useRef<HTMLDivElement>(null);
  const inst = useRef<echarts.ECharts | null>(null);
  const { prefs } = usePrefs();
  useEffect(() => {
    if (!el.current) return;
    inst.current = echarts.init(el.current, undefined, { renderer: "canvas" });
    const ro = new ResizeObserver(() => inst.current?.resize());
    ro.observe(el.current);
    return () => { ro.disconnect(); inst.current?.dispose(); inst.current = null; };
  }, []);
  useEffect(() => {
    const c = chartTheme();
    inst.current?.setOption({ backgroundColor: "transparent", animationDuration: prefs.motion === "reduced" ? 0 : 500,
      textStyle: { fontFamily: "Inter, Vazirmatn" },
      tooltip: { backgroundColor: c.surface, borderColor: c.grid, textStyle: { color: c.fg, fontSize: 12 } },
      ...option(c) }, true);
  }, [option, prefs.theme, prefs.motion, prefs.lang]);
  return <div ref={el} role="img" aria-label={ariaLabel} style={{ height, width: "100%" }} />;
}
