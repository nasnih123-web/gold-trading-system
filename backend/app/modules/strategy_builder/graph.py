"""Flow-canvas graph -> StrategyDefinition compiler (deterministic, no eval/exec, nothing is executed).

A graph is plain JSON: {"schema_version": 1, "nodes": [{id, type, params, position?, label?}],
"edges": [{source, source_port, target, target_port}]}. Every node type, its typed ports and its parameter schema
are declared in NODE_SPECS; anything else is rejected with a clear error. Compilation stages, each reporting
errors with the offending node / edge:
 1. schema    - shape, limits (<= 200 nodes, <= 400 edges), unique ids, known node types (UNSUPPORTED_NODE), params
 2. edges     - endpoints and ports exist, port types match (TYPE), one edge per single input, no duplicates
 3. cycles    - Kahn topological sort; nodes on a cycle are reported (CYCLE)
 4. rules     - required inputs, entry/exit structure, constant-vs-constant comparisons, RSI bounds, representability
                in StrategyDefinition (all-of AND any-of groups only)
 5. indicator dependencies - only indicators reachable from an entry/exit are emitted, names derived from params
 6. risk      - exactly one stop loss; position sizing can only defer to the account risk policy; risk-constraint
                nodes may only be STRICTER than the owner's risk policy
 7. final     - StrategyDefinition.model_validate (the same validator every other source goes through)
The same graph (in any node / edge order) always compiles to byte-identical JSON.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.modules.strategies.rules import StopLoss, StrategyDefinition, TakeProfit, TrailingStop

COMPILER_VERSION = "graph-compiler/1.0.0"
MAX_NODES, MAX_EDGES = 200, 400
Scalar = str | int | float | bool | None


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Pos(_M):
    x: float = 0
    y: float = 0


class NodeIn(_M):
    id: str = Field(pattern=r"^[A-Za-z0-9_\-]{1,40}$")
    type: str = Field(min_length=1, max_length=40)
    params: dict[str, Scalar] = Field(default_factory=dict, max_length=20)
    position: Pos | None = None
    label: str | None = Field(default=None, max_length=80)


class EdgeIn(_M):
    source: str = Field(max_length=40)
    source_port: str = Field(default="out", max_length=20)
    target: str = Field(max_length=40)
    target_port: str = Field(max_length=20)


class GraphIn(_M):
    schema_version: Literal[1] = 1
    nodes: list[NodeIn] = Field(max_length=MAX_NODES)
    edges: list[EdgeIn] = Field(default_factory=list, max_length=MAX_EDGES)


# ------------------------------------------------------------------------------------------- node specifications
Src = Literal["open", "high", "low", "close"]


class PriceP(_M):
    source: Src = "close"


class ConstP(_M):
    value: float


class IndicatorP(_M):
    indicator: Literal["sma", "ema", "rsi", "atr", "highest", "lowest"]
    period: Annotated[int, Field(ge=1, le=1000)]
    source: Src = "close"


class CompareP(_M):
    op: Literal["gt", "lt"]


class CrossP(_M):
    direction: Literal["above", "below"]


class NoP(_M):
    pass


class EntryP(_M):
    side: Literal["long", "short"]


class ExitP(_M):
    side: Literal["long", "short", "both"]


class TimeExitP(_M):
    bars: Annotated[int, Field(ge=1, le=100_000)]


class SizingP(_M):
    mode: Literal["risk_policy"] = "risk_policy"


class RiskP(_M):
    max_risk_per_trade_pct: Annotated[float | None, Field(gt=0, le=100)] = None
    max_open_positions: Annotated[int | None, Field(ge=1, le=1000)] = None


@dataclass(frozen=True)
class Spec:
    params: type[BaseModel]
    inputs: dict[str, str] = field(default_factory=dict)  # port -> "numeric" | "bool" | "bool*" (many)
    output: str | None = None  # "series" | "number" | "bool"
    role: str = "expr"  # expr | terminal | config


NODE_SPECS: dict[str, Spec] = {
    "price": Spec(PriceP, output="series"),
    "constant": Spec(ConstP, output="number"),
    "indicator": Spec(IndicatorP, output="series"),
    "comparison": Spec(CompareP, {"a": "numeric", "b": "numeric"}, "bool"),
    "cross": Spec(CrossP, {"a": "numeric", "b": "numeric"}, "bool"),
    "and": Spec(NoP, {"in": "bool*"}, "bool"),
    "or": Spec(NoP, {"in": "bool*"}, "bool"),
    "entry": Spec(EntryP, {"condition": "bool"}, role="terminal"),
    "exit": Spec(ExitP, {"condition": "bool"}, role="terminal"),
    "stop_loss": Spec(StopLoss, role="config"),
    "take_profit": Spec(TakeProfit, role="config"),
    "trailing_stop": Spec(TrailingStop, role="config"),
    "time_exit": Spec(TimeExitP, role="config"),
    "position_sizing": Spec(SizingP, role="config"),
    "risk_constraints": Spec(RiskP, role="config"),
}
ACCEPTS = {"numeric": {"series", "number"}, "bool": {"bool"}, "bool*": {"bool"}}


def err(code: str, message: str, node: str | None = None, edge: int | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "node_id": node, "edge_index": edge}


def canonical(graph: GraphIn) -> dict[str, Any]:
    """Semantic content only (positions and labels excluded), sorted - the basis of graph_sha256."""
    return {"schema_version": graph.schema_version,
            "nodes": sorted(({"id": n.id, "type": n.type, "params": n.params} for n in graph.nodes), key=lambda x: x["id"]),
            "edges": sorted(({"source": e.source, "source_port": e.source_port, "target": e.target,
                              "target_port": e.target_port} for e in graph.edges),
                            key=lambda x: (x["target"], x["target_port"], x["source"], x["source_port"]))}


def sha256_json(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _fmt(exc: ValidationError) -> str:
    return "; ".join(f"{'.'.join(str(x) for x in e['loc']) or 'value'}: {e['msg']}" for e in exc.errors())


class _Unrepresentable(Exception):
    pass


def compile_graph(raw: Any, risk_policy: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compile a graph. risk_policy: the owner's CONFIRMED policy limits ({"risk_per_trade": pct,
    "maximum_positions": n}) or None when none is confirmed."""
    res: dict[str, Any] = {"ok": False, "definition": None, "errors": [], "warnings": [], "compiler_version": COMPILER_VERSION,
                           "graph_sha256": None, "definition_sha256": None, "risk_constraints": None, "executed": False}
    errors: list[dict[str, Any]] = res["errors"]
    warnings: list[dict[str, Any]] = res["warnings"]
    # 1. schema
    if isinstance(raw, dict) and (len(raw.get("nodes") or []) > MAX_NODES or len(raw.get("edges") or []) > MAX_EDGES):
        errors.append(err("LIMIT", f"graph too large (max {MAX_NODES} nodes, {MAX_EDGES} edges)"))
        return res
    try:
        g = GraphIn.model_validate(raw)
    except ValidationError as exc:
        errors.append(err("SCHEMA", _fmt(exc)))
        return res
    res["graph_sha256"] = sha256_json(canonical(g))
    nodes: dict[str, NodeIn] = {}
    params: dict[str, Any] = {}
    for n in g.nodes:
        if n.id in nodes:
            errors.append(err("SCHEMA", f"duplicate node id '{n.id}'", n.id))
            continue
        nodes[n.id] = n
        spec = NODE_SPECS.get(n.type)
        if spec is None:
            errors.append(err("UNSUPPORTED_NODE", f"node type '{n.type}' is not supported by {COMPILER_VERSION}", n.id))
            continue
        try:
            params[n.id] = spec.params.model_validate(n.params)
        except ValidationError as exc:
            errors.append(err("PARAM", f"{n.type}: {_fmt(exc)}", n.id))
    # 2. edges
    incoming: dict[tuple[str, str], list[str]] = {}
    seen: set[tuple[str, str, str, str]] = set()
    for i, e in enumerate(g.edges):
        a, b = nodes.get(e.source), nodes.get(e.target)
        if a is None or b is None:
            errors.append(err("EDGE", f"edge refers to a missing node ({e.source} -> {e.target})", edge=i))
            continue
        if e.source == e.target:
            errors.append(err("CYCLE", "a node cannot connect to itself", e.source, i))
            continue
        sa, sb = NODE_SPECS.get(a.type), NODE_SPECS.get(b.type)
        if sa is None or sb is None:
            continue  # already reported as unsupported
        if sa.output is None or e.source_port != "out":
            errors.append(err("EDGE", f"'{a.type}' has no output port '{e.source_port}'", a.id, i))
            continue
        want = sb.inputs.get(e.target_port)
        if want is None:
            errors.append(err("EDGE", f"'{b.type}' has no input port '{e.target_port}'", b.id, i))
            continue
        if sa.output not in ACCEPTS[want]:
            errors.append(err("TYPE", f"{a.type} outputs {sa.output} but {b.type}.{e.target_port} expects "
                                      f"{'bool' if want.startswith('bool') else 'a number or series'}", b.id, i))
            continue
        ek = (e.source, e.source_port, e.target, e.target_port)
        if ek in seen:
            errors.append(err("EDGE", "duplicate connection", b.id, i))
            continue
        seen.add(ek)
        lst = incoming.setdefault((e.target, e.target_port), [])
        if lst and not want.endswith("*"):
            errors.append(err("EDGE", f"input '{e.target_port}' of {b.type} accepts one connection", b.id, i))
            continue
        lst.append(e.source)
    # 3. cycles (Kahn)
    succ: dict[str, list[str]] = {k: [] for k in nodes}
    indeg = dict.fromkeys(nodes, 0)
    for (tgt, _port), srcs in incoming.items():
        for s in srcs:
            succ[s].append(tgt)
            indeg[tgt] += 1
    queue = sorted(k for k, d in indeg.items() if d == 0)
    done = 0
    while queue:
        k = queue.pop()
        done += 1
        for t in succ[k]:
            indeg[t] -= 1
            if indeg[t] == 0:
                queue.append(t)
    if done < len(nodes):
        cyc = sorted(k for k, d in indeg.items() if d > 0)
        errors.append(err("CYCLE", f"the graph has a cycle through: {', '.join(cyc)}", cyc[0]))
    if errors:
        return res
    # 4. rules + 5. indicator dependencies
    used_ind: dict[str, dict[str, Any]] = {}
    consumed: set[str] = set()

    def operand(nid: str) -> str | float:
        n, p = nodes[nid], params[nid]
        consumed.add(nid)
        if n.type == "price":
            return str(p.source)
        if n.type == "constant":
            if not math.isfinite(p.value):
                raise ValueError("constant must be finite")
            return float(p.value)
        name = f"atr_{p.period}" if p.indicator == "atr" else f"{p.indicator}_{p.period}_{p.source}"
        used_ind[name] = {"type": p.indicator, "period": p.period, "source": "close" if p.indicator == "atr" else p.source}
        return name

    def expr(nid: str) -> tuple[str, Any]:
        n, p = nodes[nid], params[nid]
        consumed.add(nid)
        if n.type in ("comparison", "cross"):
            ins = [incoming.get((nid, port), []) for port in ("a", "b")]
            if not all(ins):
                raise _Rule("MISSING_INPUT", f"{n.type} needs both inputs a and b", nid)
            left, right = operand(ins[0][0]), operand(ins[1][0])
            if isinstance(left, float) and isinstance(right, float):
                raise _Rule("RULE", f"{n.type} compares two constants (always the same result)", nid)
            for side, other in ((ins[0][0], right), (ins[1][0], left)):
                sp = params[side]
                if nodes[side].type == "indicator" and sp.indicator == "rsi" and isinstance(other, float) and not 0 <= other <= 100:
                    raise _Rule("RULE", f"RSI is bounded 0..100; comparing it with {other} is always the same result", nid)
            op = p.op if n.type == "comparison" else ("cross_above" if p.direction == "above" else "cross_below")
            return ("cond", {"op": op, "left": left, "right": right})
        if n.type in ("and", "or"):
            srcs = incoming.get((nid, "in"), [])
            if len(srcs) < 2:
                raise _Rule("MISSING_INPUT", f"{n.type.upper()} needs at least two inputs", nid)
            kids = [expr(s) for s in sorted(srcs)]
            flat: list[tuple[str, Any]] = []
            for k in kids:
                flat.extend(k[1] if k[0] == n.type else [k])
            return (n.type, flat)
        raise _Rule("TYPE", f"{n.type} cannot be used as a condition", nid)

    def key(c: dict[str, Any]) -> str:
        return json.dumps(c, sort_keys=True)

    def group(e: tuple[str, Any], nid: str) -> dict[str, list[dict[str, Any]]]:
        if e[0] == "cond":
            return {"all": [e[1]], "any": []}
        if e[0] == "or":
            if any(k[0] != "cond" for k in e[1]):
                raise _Rule("UNREPRESENTABLE", "an OR that contains an AND cannot be expressed: StrategyDefinition "
                                               "supports (all of A) AND (any of B) only", nid)
            return {"all": [], "any": sorted((k[1] for k in e[1]), key=key)}
        alls = [k[1] for k in e[1] if k[0] == "cond"]
        ors = [k for k in e[1] if k[0] == "or"]
        if len(ors) > 1 or any(k[0] != "cond" for o in ors for k in o[1]):
            raise _Rule("UNREPRESENTABLE", "only one OR group (of plain conditions) can be combined with AND", nid)
        return {"all": sorted(alls, key=key), "any": sorted((k[1] for k in ors[0][1]), key=key) if ors else []}

    defn: dict[str, Any] = {}
    by_type: dict[str, list[str]] = {}
    for nid in sorted(nodes):
        by_type.setdefault(nodes[nid].type, []).append(nid)
    for t in ("entry", "exit"):
        for nid in by_type.get(t, []):
            consumed.add(nid)
            src = incoming.get((nid, "condition"), [])
            if not src:
                errors.append(err("MISSING_INPUT", f"{t} needs a condition connected", nid))
                continue
            try:
                grp = group(expr(src[0]), src[0])
            except _Rule as r:
                errors.append(err(r.code, r.message, r.node))
                continue
            except ValueError as exc:
                errors.append(err("RULE", str(exc), nid))
                continue
            sides = ["long", "short"] if params[nid].side == "both" else [params[nid].side]
            for side in sides:
                k = f"{'entry' if t == 'entry' else 'exit'}_{side}"
                if k in defn:
                    errors.append(err("RULE", f"more than one {t} for {side}", nid))
                else:
                    defn[k] = {kk: vv for kk, vv in grp.items() if vv}
    if not by_type.get("entry"):
        errors.append(err("RULE", "add at least one Entry node"))
    # 6. risk / config nodes
    for t, limit in (("stop_loss", 1), ("take_profit", 1), ("trailing_stop", 1), ("time_exit", 1),
                     ("position_sizing", 1), ("risk_constraints", 1)):
        ids = by_type.get(t, [])
        consumed.update(ids)
        if len(ids) > limit:
            errors.append(err("RULE", f"only one {t.replace('_', ' ')} node is allowed", ids[1]))
    if not by_type.get("stop_loss"):
        errors.append(err("RISK", "a Stop Loss node is required"))
    else:
        defn["stop_loss"] = params[by_type["stop_loss"][0]].model_dump()
    if by_type.get("take_profit"):
        defn["take_profit"] = params[by_type["take_profit"][0]].model_dump()
    if by_type.get("trailing_stop"):
        defn["trailing_stop"] = params[by_type["trailing_stop"][0]].model_dump()
    if by_type.get("time_exit"):
        defn["exit_after_bars"] = params[by_type["time_exit"][0]].bars
    if by_type.get("risk_constraints"):
        rc = params[by_type["risk_constraints"][0]].model_dump()
        rid = by_type["risk_constraints"][0]
        res["risk_constraints"] = rc
        if not risk_policy:
            warnings.append(err("RISK", "no confirmed risk policy: constraints are recorded with the version but the "
                                        "risk engine still needs an owner-confirmed policy", rid))
        else:
            pol_r, pol_n = risk_policy.get("risk_per_trade"), risk_policy.get("maximum_positions")
            if rc["max_risk_per_trade_pct"] is not None and pol_r is not None and rc["max_risk_per_trade_pct"] > float(pol_r):
                errors.append(err("RISK", f"risk per trade {rc['max_risk_per_trade_pct']}% is looser than the policy "
                                          f"({pol_r}%); a strategy can only tighten the policy", rid))
            if rc["max_open_positions"] is not None and pol_n is not None and rc["max_open_positions"] > int(pol_n):
                errors.append(err("RISK", f"max open positions {rc['max_open_positions']} exceeds the policy ({pol_n})", rid))
    for nid, n in sorted(nodes.items()):
        if nid not in consumed:
            warnings.append(err("UNUSED_NODE", f"{n.type} node is not connected to an entry or exit and is ignored", nid))
    if errors:
        return res
    defn["indicators"] = dict(sorted(used_ind.items()))
    # 7. final gate
    try:
        model = StrategyDefinition.model_validate(defn)
    except ValidationError as exc:
        errors.append(err("SCHEMA", _fmt(exc)))
        return res
    out = model.model_dump(mode="json")
    res.update(ok=True, definition=out, definition_sha256=sha256_json(out))
    return res


class _Rule(Exception):
    def __init__(self, code: str, message: str, node: str | None) -> None:
        super().__init__(message)
        self.code, self.message, self.node = code, message, node
