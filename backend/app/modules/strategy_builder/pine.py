"""Partial Pine Script v5 -> GTS rule DSL converter (static text analysis; the script is never executed).

Supported (everything else is reported line by line as unsupported, never silently dropped):
* `name = ta.ema|ta.sma|ta.rsi(source, length)`, `ta.atr(length)`, `ta.highest|ta.lowest(source, length)`
* conditions: `ta.crossover(a, b)`, `ta.crossunder(a, b)`, `a > b`, `a < b`, joined by `and` / `or` (not mixed)
* `strategy.entry("id", strategy.long|strategy.short, when=cond)` or `if cond` followed by an indented entry
* `strategy.close("id", when=cond)` / `if cond` + `strategy.close(...)` -> exit rules
* `strategy.exit(..., stop=..., limit=...)` is NOT translated (price-level exits need context); a default stop is
  required and reported.
There is no guarantee that any given script converts; the result is a DRAFT the owner must review and validate.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from app.modules.strategies.rules import StrategyDefinition

IND = re.compile(r"^(\w+)\s*=\s*ta\.(ema|sma|rsi|highest|lowest)\(\s*(open|high|low|close)\s*,\s*(\d+)\s*\)\s*$")
ATR = re.compile(r"^(\w+)\s*=\s*ta\.atr\(\s*(\d+)\s*\)\s*$")
COND_VAR = re.compile(r"^(\w+)\s*=\s*(.+)$")
ENTRY = re.compile(r'strategy\.entry\(\s*"[^"]*"\s*,\s*strategy\.(long|short)\s*(?:,\s*when\s*=\s*(.+))?\)\s*$')
CLOSE = re.compile(r'strategy\.close\(\s*"[^"]*"\s*(?:,\s*when\s*=\s*(.+))?\)\s*$')
IF = re.compile(r"^if\s+(.+)$")
CROSS = re.compile(r"^ta\.(crossover|crossunder)\(\s*([\w.]+)\s*,\s*([\w.]+)\s*\)$")
CMP = re.compile(r"^([\w.]+)\s*(>|<)\s*([\w.]+)$")
SOURCES = {"open", "high", "low", "close"}


def unwrap(x: str) -> str:
    """Remove outer parentheses only when they enclose the whole expression."""
    x = x.strip()
    while x.startswith("(") and x.endswith(")"):
        depth = 0
        for i, ch in enumerate(x):
            depth += ch == "("
            depth -= ch == ")"
            if depth == 0 and i < len(x) - 1:
                return x
        x = x[1:-1].strip()
    return x


class Converter:
    def __init__(self) -> None:
        self.indicators: dict[str, dict[str, Any]] = {}
        self.conds: dict[str, str] = {}
        self.groups: dict[str, dict[str, list[dict[str, Any]]]] = {}
        self.unsupported: list[dict[str, Any]] = []
        self.notes: list[str] = []

    def operand(self, tok: str) -> str | float:
        tok = tok.strip()
        try:
            return float(tok)
        except ValueError:
            pass
        if tok in SOURCES or tok in self.indicators:
            return tok
        raise ValueError(f"unknown operand '{tok}'")

    def condition(self, expr: str) -> dict[str, list[dict[str, Any]]]:
        expr = unwrap(expr)
        if expr in self.conds:
            expr = self.conds[expr]
        has_and, has_or = " and " in expr, " or " in expr
        if has_and and has_or:
            raise ValueError("mixed and/or in one expression is not supported")
        parts = re.split(r"\s+(?:and|or)\s+", expr)
        out = []
        for part in parts:
            part = unwrap(part)
            if part in self.conds:
                part = unwrap(self.conds[part])
            m = CROSS.match(part)
            if m:
                op = "cross_above" if m.group(1) == "crossover" else "cross_below"
                out.append({"op": op, "left": self.operand(m.group(2)), "right": self.operand(m.group(3))})
                continue
            m = CMP.match(part)
            if m:
                out.append({"op": "gt" if m.group(2) == ">" else "lt", "left": self.operand(m.group(1)), "right": self.operand(m.group(3))})
                continue
            raise ValueError(f"unsupported condition '{part}'")
        return {"any" if has_or else "all": out}

    def run(self, source: str) -> dict[str, Any]:
        lines = source.splitlines()
        pending_if: tuple[int, str] | None = None
        for no, raw in enumerate(lines, start=1):
            line = raw.split("//", 1)[0].rstrip()
            st = line.strip()
            if not st or st.startswith(("//@version", "indicator(", "strategy(")) or st.startswith("//"):
                continue
            indented = line[:1] in (" ", "\t")
            try:
                if pending_if and indented:
                    self._action(st, pending_if[1], pending_if[0])
                    continue
                pending_if = None
                if m := IND.match(st):
                    self.indicators[m.group(1)] = {"type": m.group(2), "period": int(m.group(4)), "source": m.group(3)}
                elif m := ATR.match(st):
                    self.indicators[m.group(1)] = {"type": "atr", "period": int(m.group(2))}
                elif m := IF.match(st):
                    pending_if = (no, m.group(1))
                elif st.startswith(("strategy.entry", "strategy.close")):
                    self._action(st, None, no)
                elif st.startswith("strategy.exit"):
                    self.unsupported.append({"line": no, "text": st, "reason": "strategy.exit price levels are not translated"})
                elif m := COND_VAR.match(st):
                    self.condition(m.group(2))  # validate
                    self.conds[m.group(1)] = m.group(2)
                else:
                    self.unsupported.append({"line": no, "text": st, "reason": "statement not supported"})
            except ValueError as exc:
                self.unsupported.append({"line": no, "text": st, "reason": str(exc)})
        defn: dict[str, Any] = {"indicators": self.indicators, **self.groups,
                                "stop_loss": {"type": "atr", "value": 2.0, "period": 14}}
        self.notes.append("Stop loss defaulted to 2 x ATR(14): Pine stop levels were not translated. Review before use.")
        errors: list[str] = []
        try:
            StrategyDefinition.model_validate(defn)
        except ValidationError as exc:
            errors = [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return {"definition": defn, "valid": not errors, "errors": errors, "unsupported": self.unsupported, "notes": self.notes,
                "status": "DRAFT", "executed": False}

    def _action(self, st: str, cond: str | None, no: int) -> None:
        if m := ENTRY.match(st):
            c = cond or m.group(2)
            if not c:
                raise ValueError("entry without a condition")
            key = "entry_long" if m.group(1) == "long" else "entry_short"
            self.groups[key] = self.condition(c)
        elif m := CLOSE.match(st):
            c = cond or m.group(1)
            if not c:
                raise ValueError("close without a condition")
            g = self.condition(c)
            self.groups["exit_long"] = g
            self.groups["exit_short"] = g
            self.notes.append(f"line {no}: strategy.close applied to both long and short exits")
        else:
            raise ValueError("unsupported action inside if-block")


def convert_pine(source: str) -> dict[str, Any]:
    if len(source) > 200_000:
        return {"valid": False, "errors": ["script too large"], "unsupported": [], "notes": [], "definition": None,
                "status": "DRAFT", "executed": False}
    return Converter().run(source)
