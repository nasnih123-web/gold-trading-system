import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

// ECharts needs a real canvas; chart rendering is covered by the Playwright screenshot run instead.
vi.mock("@/design-system/chart", () => ({ EChart: () => null, baseAxis: () => ({}), chartTheme: () => ({}), cssVar: () => "" }));

class RO { observe() {} unobserve() {} disconnect() {} }
(globalThis as unknown as { ResizeObserver: typeof RO }).ResizeObserver = RO;
window.matchMedia = window.matchMedia || ((q: string) => ({ matches: false, media: q, onchange: null, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false }) as unknown as MediaQueryList);
globalThis.fetch = vi.fn(() => Promise.reject(new Error("offline in tests"))) as unknown as typeof fetch;
