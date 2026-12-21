import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";
import { DataTable } from "@/design-system/ui";

const rows = Array.from({ length: 12 }, (_, i) => ({ id: String(i), v: 12 - i }));
function T() {
  return <PrefsProvider initial={{ lang: "en" }}><I18nProvider>
    <DataTable caption="t" pageSize={5} rowKey={(r) => r.id} rows={rows} columns={[{ key: "v", header: "Value", sort: (r) => r.v, render: (r) => String(r.v) }]} />
  </I18nProvider></PrefsProvider>;
}

describe("DataTable", () => {
  it("paginates", async () => {
    render(<T />);
    expect(screen.getAllByRole("row")).toHaveLength(6);
    await userEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(screen.getByText("2 / 3")).toBeInTheDocument();
  });
  it("sorts ascending on header click", async () => {
    render(<T />);
    await userEvent.click(screen.getByRole("button", { name: /Value/ }));
    expect(screen.getAllByRole("row")[1].textContent).toBe("1");
    expect(screen.getByRole("columnheader")).toHaveAttribute("aria-sort", "ascending");
  });
});
