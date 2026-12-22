// Increment 10 dependency audit guards: keep the shipped app out of reach of the accepted advisories.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(`${process.cwd()}/${p}`, "utf8");

describe("release audit exposure guards", () => {
  it("never registers the ECharts Lines series (GHSA-fgmj-fm8m-jvvx: XSS in its default tooltip, echarts < 6.1.0)", () => {
    const chart = src("src/design-system/chart.tsx");
    expect(chart).toMatch(/from "echarts\/charts"/);
    expect(chart).not.toMatch(/\bLinesChart\b/);
    expect(chart).not.toMatch(/type:\s*["']lines["']/);
  });

  it("pins the patched MCP server SDK pulled in by the glass renderer (GHSA-jm63-cq47-j5jp and others)", () => {
    const pkg = JSON.parse(src("package.json")) as { overrides?: Record<string, string> };
    expect(pkg.overrides?.["@modelcontextprotocol/server"]).toBe("^2.3.0");
  });
});
