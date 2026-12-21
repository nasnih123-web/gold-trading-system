import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";

const css = readFileSync(`${process.cwd()}/src/design-system/tokens.css`, "utf8");
function block(sel: string) { const i = css.indexOf(sel); return css.slice(i, css.indexOf("}", i)); }
function v(b: string, name: string) { const m = b.match(new RegExp(`--${name}:\\s*(#[0-9A-Fa-f]{6})`)); if (!m) throw new Error(name); return m[1]; }
function lum(hex: string) { const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; }
function ratio(a: string, b: string) { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); }

describe.each([["dark", '[data-theme="dark"]'], ["light", '[data-theme="light"]']])("WCAG AA contrast — %s", (_n, sel) => {
  const b = block(sel);
  it.each(["text", "text-2", "text-3", "gold", "teal", "pos", "neg", "warn"])("--%s on --surface ≥ 4.5:1", (tok) => {
    expect(ratio(v(b, tok), v(b, "surface"))).toBeGreaterThanOrEqual(4.5);
  });
  it.each(["text", "text-2"])("--%s on --bg ≥ 4.5:1", (tok) => {
    expect(ratio(v(b, tok), v(b, "bg"))).toBeGreaterThanOrEqual(4.5);
  });
});
