// Increment 10 dependency audit guards: keep the shipped app out of reach of the accepted advisories.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(`${process.cwd()}/${p}`, "utf8");

describe("release audit exposure guards", () => {
  it("depends on the fixed echarts (>= 6.1.0, GHSA-fgmj-fm8m-jvvx) so no audit exception is needed", () => {
    const pkg = JSON.parse(src("package.json")) as { dependencies: Record<string, string> };
    const [major, minor] = pkg.dependencies.echarts.replace(/^[\^~]/, "").split(".").map(Number);
    expect(major > 6 || (major === 6 && minor >= 1)).toBe(true);
  });

  it("never registers the ECharts Lines series (defence in depth; GHSA-fgmj-fm8m-jvvx affected its default tooltip)", () => {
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
