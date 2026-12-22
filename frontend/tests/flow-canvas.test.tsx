import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { PrefsProvider } from "@/app/prefs";
import { I18nProvider } from "@/i18n";

const apiPost = vi.fn();
const apiGet = vi.fn();
vi.mock("@/services/api", async (orig) => ({ ...(await orig<typeof import("@/services/api")>()), apiPost: (...a: unknown[]) => apiPost(...a), apiGet: (...a: unknown[]) => apiGet(...a) }));

import FlowCanvas from "@/features/builder/FlowCanvas";
import { addNode, canConnect, connect, emptyGraph, sampleGraph } from "@/features/builder/graph";

const wrap = (ui: React.ReactNode) => render(<PrefsProvider initial={{ lang: "en" }}><I18nProvider>{ui}</I18nProvider></PrefsProvider>);

describe("flow graph model", () => {
  it("type-checks ports, allows one edge per single input and rejects cycles", () => {
    let g = emptyGraph();
    g = addNode(g, "indicator", "i"); g = addNode(g, "constant", "k"); g = addNode(g, "comparison", "c"); g = addNode(g, "and", "a1"); g = addNode(g, "and", "a2"); g = addNode(g, "entry", "e");
    expect(canConnect(g, "i", "a1", "in")).toMatchObject({ ok: false, reason: expect.stringContaining("type mismatch") });
    expect(canConnect(g, "e", "c", "a")).toMatchObject({ ok: false, reason: expect.stringContaining("no output") });
    g = connect(g, "i", "c", "a");
    expect(canConnect(g, "k", "c", "a")).toMatchObject({ ok: false, reason: expect.stringContaining("already has") });
    g = connect(g, "k", "c", "b");
    g = connect(g, "c", "a1", "in"); g = connect(g, "a1", "a2", "in");
    expect(canConnect(g, "a2", "a1", "in")).toMatchObject({ ok: false, reason: expect.stringContaining("cycle") });
    expect(canConnect(g, "a1", "a1", "in")).toMatchObject({ ok: false });
    expect(canConnect(g, "a2", "e", "condition")).toEqual({ ok: true });
  });
});

describe("FlowCanvas component", () => {
  beforeEach(() => { apiPost.mockReset(); apiGet.mockReset(); });
  it("adds and connects nodes, compiles on the backend and shows compile errors on the node", async () => {
    apiPost.mockResolvedValueOnce({ ok: false, definition: null, compiler_version: "graph-compiler/1.0.0", graph_sha256: "x", definition_sha256: null, warnings: [],
      errors: [{ code: "RISK", message: "a Stop Loss node is required", node_id: null, edge_index: null }, { code: "MISSING_INPUT", message: "OR needs at least two inputs", node_id: "or_1", edge_index: null }] });
    wrap(<FlowCanvas initial={sampleGraph()} />);
    fireEvent.click(screen.getByRole("button", { name: "Add OR" }));
    expect(screen.getByRole("button", { name: "Node or_1" })).toBeInTheDocument();
    // connect cross -> OR (valid), then try an invalid type connection indicator -> OR
    fireEvent.click(screen.getByRole("button", { name: "Output of x" }));
    fireEvent.click(screen.getByRole("button", { name: "Input in of or_1" }));
    fireEvent.click(screen.getByRole("button", { name: "Output of fast" }));
    fireEvent.click(screen.getByRole("button", { name: "Input in of or_1" }));
    expect(screen.getByRole("alert")).toHaveTextContent("type mismatch");
    fireEvent.click(screen.getByRole("button", { name: "Compile" }));
    await waitFor(() => expect(screen.getByTestId("compile-result")).toHaveTextContent("2 error(s)"));
    expect(screen.getByText(/a Stop Loss node is required/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Node or_1" })).toHaveAttribute("data-error", "true");
    const [path, body] = apiPost.mock.calls[0] as [string, { graph: { nodes: { id: string }[]; edges: { source: string; target: string; target_port: string }[] } }];
    expect(path).toBe("/strategy-builder/graphs/compile");
    expect(body.graph.nodes.map((n) => n.id)).toContain("or_1");
    expect(body.graph.edges).toContainEqual({ source: "x", source_port: "out", target: "or_1", target_port: "in" });
    expect(body.graph.edges.filter((e) => e.target === "or_1")).toHaveLength(1);
  });
  it("saves versions, publishes and edits parameters", async () => {
    apiPost.mockResolvedValueOnce({ graph_key: "k1", version: 1, compile: { ok: true, definition: { stop_loss: {} }, errors: [], warnings: [], compiler_version: "graph-compiler/1.0.0", graph_sha256: "a", definition_sha256: "b" } })
      .mockResolvedValueOnce({ graph_key: "k1", version: 2, compile: { ok: true, definition: {}, errors: [], warnings: [], compiler_version: "graph-compiler/1.0.0", graph_sha256: "a", definition_sha256: "b" } })
      .mockResolvedValueOnce({ strategy_id: "s1", version: 1 });
    wrap(<FlowCanvas initial={sampleGraph()} />);
    fireEvent.pointerDown(screen.getByRole("button", { name: "Node fast" }));
    fireEvent.change(screen.getByLabelText("period"), { target: { value: "34" } });
    fireEvent.click(screen.getByRole("button", { name: "Save version" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved as version 1"));
    const saved = apiPost.mock.calls[0][1] as { graph: { nodes: { id: string; params: { period?: number } }[] }; graph_key: string | null };
    expect(saved.graph_key).toBeNull();
    expect(saved.graph.nodes.find((n) => n.id === "fast")?.params.period).toBe(34);
    fireEvent.click(screen.getByRole("button", { name: "Save version" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("Saved as version 2"));
    expect((apiPost.mock.calls[1][1] as { graph_key: string }).graph_key).toBe("k1");
    fireEvent.click(screen.getByRole("button", { name: "Publish" }));
    await waitFor(() => expect(apiPost.mock.calls[2][0]).toBe("/strategy-builder/graphs/k1/versions/2/publish"));
    fireEvent.keyDown(screen.getByRole("button", { name: "Node tp" }), { key: "Delete" });
    expect(screen.queryByRole("button", { name: "Node tp" })).toBeNull();
  });
});

describe("MQL5 report", () => {
  it("shows blocked imports and order functions and never claims conversion", async () => {
    const { Mql5Report } = await import("@/features/Builder");
    wrap(<Mql5Report r={{ executed: false, convertible: false, handlers: [{ name: "OnTick" }], inputs: [], suggested_indicators: [{ type: "ema", period: 50, source: "close", line: 3 }],
      summary: { blocked: true, has_trading_calls: true }, findings: [{ severity: "BLOCKED", line: 2, code: "IMPORT", message: '#import "x.dll" (DLL) - external code is never loaded or called' },
        { severity: "TRADING", line: 9, code: "ORDER_FUNCTION", message: "OrderSend() places or changes orders - reported only, never executed" }] }} />);
    expect(screen.getByText("not convertible")).toBeInTheDocument();
    expect(screen.getByText("contains blocked code")).toBeInTheDocument();
    expect(screen.getByText(/x.dll/)).toBeInTheDocument();
    expect(screen.getByText(/ema\(50, close\)/)).toBeInTheDocument();
  });
});
