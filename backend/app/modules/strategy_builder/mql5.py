"""Limited MQL5 static analyzer / parser. The source is tokenized as TEXT and never compiled, loaded or executed.

What it reports (every finding has a line number and severity):
 * BLOCKED  - `#import` blocks and the DLL / ex5 modules they name, `#resource`, WebRequest, socket and file calls,
              ShellExecute-style names: this app will never run them.
 * TRADING  - order functions (OrderSend, OrderSendAsync, CTrade.Buy/Sell/PositionOpen/..., PositionClose, ...):
              reported, never executed; the app has no path from imported code to an order.
 * UNKNOWN  - called identifiers that are neither MQL5 functions known to this analyzer nor defined in the file.
 * INFO     - #property / #include lines, event handlers (OnInit, OnTick, ...), `input` parameters, recognised
              indicator calls (iMA / iRSI / iATR with literal arguments are mapped to a SUGGESTED indicator).
Conversion: NOT SUPPORTED. MQL5 is imperative (state, loops, order management); the analyzer never claims a
strategy translation. `convertible` is always false; suggestions are hints for building the rules by hand.
"""

from __future__ import annotations

import re
from typing import Any

ANALYZER_VERSION = "mql5-analyzer/1.0.0"
MAX_SOURCE = 200_000
MAX_TOKENS = 100_000

HANDLERS = {"OnInit", "OnDeinit", "OnTick", "OnTimer", "OnTrade", "OnTradeTransaction", "OnChartEvent", "OnBookEvent",
            "OnCalculate", "OnStart", "OnTester", "OnTesterInit", "OnTesterPass", "OnTesterDeinit"}
TRADING = {"OrderSend", "OrderSendAsync", "OrderCheck", "OrderCalcMargin", "PositionOpen", "PositionClose",
           "PositionModify", "PositionClosePartial", "Buy", "Sell", "BuyLimit", "SellLimit", "BuyStop", "SellStop",
           "OrderOpen", "OrderModify", "OrderDelete", "PositionCloseBy"}
BLOCKED = {"WebRequest", "SocketCreate", "SocketConnect", "SocketSend", "SocketRead", "SocketTlsHandshake",
           "FileOpen", "FileWrite", "FileWriteString", "FileDelete", "FileMove", "FileCopy", "ShellExecuteW",
           "ShellExecuteA", "WinExec", "CreateProcessW", "SendMail", "SendFTP", "SendNotification", "ResourceCreate",
           "TerminalClose", "ExpertRemove"}
KNOWN = {
    # indicators
    "iMA", "iRSI", "iATR", "iMACD", "iBands", "iStochastic", "iCCI", "iADX", "iMomentum", "iCustom", "iHigh", "iLow",
    "iClose", "iOpen", "iTime", "iVolume", "iHighest", "iLowest", "iBars", "iBarShift", "IndicatorRelease",
    # series / buffers / market info
    "CopyBuffer", "CopyRates", "CopyClose", "CopyOpen", "CopyHigh", "CopyLow", "CopyTime", "CopyTickVolume",
    "ArraySetAsSeries", "ArrayResize", "ArraySize", "ArrayInitialize", "ArrayMaximum", "ArrayMinimum", "ArrayCopy",
    "SymbolInfoDouble", "SymbolInfoInteger", "SymbolInfoString", "SymbolInfoTick", "SymbolSelect",
    "AccountInfoDouble", "AccountInfoInteger", "AccountInfoString", "PositionSelect", "PositionSelectByTicket",
    "PositionGetDouble", "PositionGetInteger", "PositionGetString", "PositionsTotal", "PositionGetSymbol",
    "PositionGetTicket", "OrdersTotal", "OrderGetTicket", "OrderSelect", "OrderGetDouble", "OrderGetInteger",
    "HistorySelect", "HistoryDealsTotal", "HistoryDealGetTicket", "HistoryDealGetDouble", "HistoryDealGetInteger",
    "Bars", "TimeCurrent", "TimeLocal", "TimeGMT", "TimeToStruct", "TimeToString", "StructToTime", "Period", "Symbol",
    "Point", "Digits", "RefreshRates", "SeriesInfoInteger", "TerminalInfoInteger", "MQLInfoInteger",
    # math / string / misc
    "NormalizeDouble", "MathAbs", "MathMax", "MathMin", "MathPow", "MathSqrt", "MathRound", "MathFloor", "MathCeil",
    "MathLog", "MathExp", "MathMod", "fabs", "fmax", "fmin", "DoubleToString", "IntegerToString", "StringFormat",
    "StringLen", "StringFind", "StringSubstr", "StringToDouble", "StringToInteger", "Print", "PrintFormat", "Comment",
    "Alert", "GetLastError", "ResetLastError", "EventSetTimer", "EventKillTimer", "Sleep", "IsStopped", "ZeroMemory",
    "ObjectCreate", "ObjectDelete", "ObjectSetInteger", "ObjectSetDouble", "ObjectSetString", "ChartRedraw",
    "SetIndexBuffer", "PlotIndexSetInteger", "IndicatorSetString", "GlobalVariableGet", "GlobalVariableSet",
    "MarketInfo", "SetDeviationInSet", "SetExpertMagicNumber", "SetTypeFilling", "ResultRetcode", "ResultOrder",
}
KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "do", "else", "case", "new", "delete", "operator",
            "int", "double", "bool", "string", "void", "long", "ulong", "uint", "datetime", "color", "float", "char",
            "short", "uchar", "ushort", "enum", "struct", "class", "const", "static", "input", "sinput", "extern"}
TOKEN = re.compile(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|#[a-z]+[^\n]*|[A-Za-z_]\w*|\d+(?:\.\d+)?|\S",
                   re.S)
FUNC_DEF = re.compile(r"\b(?:void|int|double|bool|string|long|ulong|datetime|float|uint)\s+([A-Za-z_]\w*)\s*\(")
INPUT = re.compile(r"^\s*(?:input|sinput|extern)\s+(\w+)\s+(\w+)\s*=\s*([^;]+);", re.M)
IMA = re.compile(r"\biMA\s*\(\s*[\w.]+\s*,\s*[\w.]+\s*,\s*(\d+)\s*,\s*\d+\s*,\s*(MODE_EMA|MODE_SMA)\s*,\s*PRICE_(CLOSE|OPEN|HIGH|LOW)\s*\)")
IRSI = re.compile(r"\biRSI\s*\(\s*[\w.]+\s*,\s*[\w.]+\s*,\s*(\d+)\s*,\s*PRICE_(CLOSE|OPEN|HIGH|LOW)\s*\)")
IATR = re.compile(r"\biATR\s*\(\s*[\w.]+\s*,\s*[\w.]+\s*,\s*(\d+)\s*\)")


DECL = {"void", "int", "double", "bool", "string", "long", "ulong", "uint", "datetime", "float", "char", "short",
        "class", "struct", "enum", "color", "uchar", "ushort"}


def _finding(f: list[dict[str, Any]], severity: str, line: int, code: str, message: str) -> None:
    f.append({"severity": severity, "line": line, "code": code, "message": message})


def analyze_mql5(source: str) -> dict[str, Any]:
    res: dict[str, Any] = {"analyzer_version": ANALYZER_VERSION, "executed": False, "convertible": False,
                           "conversion": "NOT_SUPPORTED", "findings": [], "handlers": [], "inputs": [], "imports": [],
                           "includes": [], "functions_defined": [], "imported_functions": [], "unknown_functions": [],
                           "suggested_indicators": [], "summary": {}}
    f: list[dict[str, Any]] = res["findings"]
    if len(source) > MAX_SOURCE:
        _finding(f, "BLOCKED", 0, "TOO_LARGE", f"source larger than {MAX_SOURCE} characters is refused")
        res["summary"] = {"by_severity": {"BLOCKED": 1}, "blocked": True, "has_trading_calls": False, "lines": 0}
        return res
    if "\x00" in source:
        _finding(f, "BLOCKED", 0, "BINARY", "binary content (a compiled .ex5?) is refused")
        res["summary"] = {"by_severity": {"BLOCKED": 1}, "blocked": True, "has_trading_calls": False, "lines": 0}
        return res
    code_only = re.sub(r"//[^\n]*|/\*.*?\*/", " ", source, flags=re.S)
    in_import: str | None = None
    defined: set[str] = set()
    imported: dict[str, int] = {}
    calls: list[tuple[str, int, str]] = []  # (name, line, previous identifier)
    line, pos, prev = 1, 0, ""
    for count, m in enumerate(TOKEN.finditer(source)):
        if count >= MAX_TOKENS:
            _finding(f, "BLOCKED", line, "TOO_MANY_TOKENS", f"analysis stopped after {MAX_TOKENS} tokens")
            break
        line += source.count("\n", pos, m.start())
        pos = m.start()
        tok = m.group(0)
        if tok.startswith(("//", "/*", '"', "'")):
            continue
        if tok.startswith("#"):
            d = tok.split()[0]
            arg = tok[len(d):].strip()
            if d == "#import":
                mod = arg.strip('"')
                if mod:
                    in_import = mod
                    kind = "DLL" if mod.lower().endswith(".dll") or "." not in mod else "MQL5_MODULE"
                    res["imports"].append({"line": line, "module": mod, "kind": kind})
                    _finding(f, "BLOCKED", line, "IMPORT", f'#import "{mod}" ({kind}) - external code is never loaded or called')
                else:
                    in_import = None
            elif d == "#include":
                res["includes"].append({"line": line, "file": arg})
                _finding(f, "INFO", line, "INCLUDE", f"#include {arg} - included files are not analysed")
            elif d == "#resource":
                _finding(f, "BLOCKED", line, "RESOURCE", "#resource (embedded files / programs) is refused")
            elif d == "#property":
                _finding(f, "INFO", line, "PROPERTY", tok.strip())
            continue
        if not (tok[0].isalpha() or tok[0] == "_"):
            if tok != "(":
                prev = "" if tok not in ("*", "&") else prev
            continue
        followed_by_paren = re.match(r"\s*\(", source[m.end():m.end() + 200]) is not None
        if followed_by_paren:
            if prev in DECL:
                if in_import is not None:
                    imported[tok] = line
                else:
                    defined.add(tok)
                    if tok in HANDLERS:
                        res["handlers"].append({"name": tok, "line": line})
            else:
                calls.append((tok, line, prev))
        prev = tok
    res["functions_defined"] = sorted(defined)
    res["imported_functions"] = [{"name": k, "line": v} for k, v in sorted(imported.items(), key=lambda kv: kv[1])]
    unknown: dict[str, int] = {}
    for name, ln, _p in calls:
        if name in imported:
            _finding(f, "BLOCKED", ln, "DLL_CALL", f"{name}() is an imported external function - never called")
        elif name in TRADING:
            _finding(f, "TRADING", ln, "ORDER_FUNCTION", f"{name}() places or changes orders - reported only, never executed")
        elif name in BLOCKED:
            _finding(f, "BLOCKED", ln, "UNSAFE_FUNCTION", f"{name}() (network / file / process access) is refused")
        elif name in KNOWN or name in KEYWORDS or name in defined or name in HANDLERS:
            continue
        else:
            unknown.setdefault(name, ln)
    res["unknown_functions"] = [{"name": k, "line": v} for k, v in sorted(unknown.items(), key=lambda kv: kv[1])]
    for u in res["unknown_functions"]:
        _finding(f, "UNKNOWN", u["line"], "UNKNOWN_FUNCTION",
                 f"{u['name']}() is not an MQL5 function known to this analyzer and is not defined in this file")
    ln_of = lambda m: code_only.count("\n", 0, m.start()) + 1  # noqa: E731
    for m in INPUT.finditer(code_only):
        res["inputs"].append({"type": m.group(1), "name": m.group(2), "default": m.group(3).strip(), "line": ln_of(m)})
    for m in IMA.finditer(code_only):
        res["suggested_indicators"].append({"type": "ema" if m.group(2) == "MODE_EMA" else "sma",
                                            "period": int(m.group(1)), "source": m.group(3).lower(), "line": ln_of(m)})
    for m in IRSI.finditer(code_only):
        res["suggested_indicators"].append({"type": "rsi", "period": int(m.group(1)), "source": m.group(2).lower(),
                                            "line": ln_of(m)})
    for m in IATR.finditer(code_only):
        res["suggested_indicators"].append({"type": "atr", "period": int(m.group(1)), "source": "close", "line": ln_of(m)})
    if not res["handlers"]:
        _finding(f, "INFO", 1, "NO_HANDLER", "no MQL5 event handler (OnTick / OnInit / OnCalculate ...) found")
    f.sort(key=lambda x: (x["line"], x["severity"], x["code"]))
    sev: dict[str, int] = {}
    for x in f:
        sev[x["severity"]] = sev.get(x["severity"], 0) + 1
    res["summary"] = {"by_severity": sev, "blocked": sev.get("BLOCKED", 0) > 0,
                      "has_trading_calls": sev.get("TRADING", 0) > 0, "lines": source.count("\n") + 1}
    return res
