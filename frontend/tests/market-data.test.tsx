import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { ProvenanceBadge, QualityBadge, StalenessBadge } from "@/features/common";
import type { QuoteRow } from "@/services/api";

const q = (over: Partial<QuoteRow>): QuoteRow => ({ instrument_id: "i", symbol: "XAUUSD", provider_id: "oanda", bid: "2650.1", ask: "2650.4", last_price: "2650.25",
  change_pct: null, event_timestamp: "2026-12-22T10:00:00+00:00", data_quality: "REAL", provenance: "REAL", is_demo: false,
  staleness: { state: "FRESH", age_seconds: 12, max_age_seconds: 300 }, quality: { score: 100, reasons: ["base 100 for REAL"] }, ...over });
const wrap = (ui: React.ReactNode, lang: "en" | "fa" = "en") => render(<PrefsProvider initial={{ lang }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("Market data provenance and staleness badges", () => {
  it("labels fresh REAL data with its age and score", () => {
    wrap(<><ProvenanceBadge p="REAL" /><StalenessBadge q={q({})} /><QualityBadge q={q({})} /></>);
    expect(screen.getByText("REAL")).toBeInTheDocument();
    expect(screen.getByText("Fresh 12s")).toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();
  });
  it("never lets DEMO or stale data look fresh", () => {
    const stale = q({ provenance: "DEMO", data_quality: "DEMO", staleness: { state: "STALE", age_seconds: 900, max_age_seconds: 300 }, quality: { score: 10, reasons: ["capped at 10"] } });
    wrap(<><ProvenanceBadge p={stale.provenance} /><StalenessBadge q={stale} /><QualityBadge q={stale} /></>);
    expect(screen.getByText("DEMO")).toBeInTheDocument();
    expect(screen.getByText("Stale 15m")).toBeInTheDocument();
    expect(screen.getByText("10").closest("[title]")?.getAttribute("title")).toContain("capped");
  });
  it("renders Persian labels and shows missing timestamps", () => {
    wrap(<StalenessBadge q={q({ staleness: { state: "NO_TIMESTAMP", age_seconds: null, max_age_seconds: 300 } })} />, "fa");
    expect(screen.getByText("بدون زمان")).toBeInTheDocument();
  });
});
