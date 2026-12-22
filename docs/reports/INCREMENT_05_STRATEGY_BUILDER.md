# Increment 5 — Strategy Builder: flow canvas, safe compiler, Pine / MQL5, natural language

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §7 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** the flow canvas is no longer a preview. It is a typed node graph that the backend compiles,
deterministically and without eval/exec, into the same `StrategyDefinition` every other source uses; graphs are saved as
immutable versions and can be published as strategy versions that record the compiler version and the source hash. The
compiler refuses what the rule schema cannot express (deeper AND/OR nesting) rather than approximating it. MQL5 gets a
static analyzer only — no conversion is claimed. The NL builder works through a backend endpoint that strips any risk /
sizing / order field the AI adds and saves a reviewable DRAFT; it still needs an AI key the owner has not configured.

## 1. Commits

| Commit | Content |
|---|---|
| `ec723a8` | Backend: `strategy_builder/graph.py` (compiler), `routes/builder.py` (graphs, compile, publish, MQL5, NL), `strategy_builder/mql5.py`, `strategy_builder/nl.py`, Pine 1.1 in `pine.py`, trace fields on `/strategies`, `tests/test_inc05_builder.py` (30), PostgreSQL re-runs |
| `168a5b2` | (shared) migration `0009_chart_builder`: `strategy_graphs`, `strategy_versions.compiler_version / source_sha256 / origin` |
| `7fef221` | Frontend: `features/builder/graph.ts`, `features/builder/FlowCanvas.tsx`, Builder tabs (MQL5 report, NL via backend); `frontend/tests/flow-canvas.test.tsx` (4) |
| this report commit | report, evidence, KNOWN_ISSUES #8/#49/#53 |

## 2. Flow canvas (§7.1)

| Item | Status | Evidence |
|---|---|---|
| Node types: Indicator, Price Input, Comparison, AND, OR, Cross Above/Below, Entry, Exit, Stop Loss, Take Profit, Trailing Stop, Time Exit, Position Sizing, Risk Constraints (+ Constant) | FIXED | `graph.py` `NODE_SPECS`, `graph.ts` `NODE_DEFS`; `/strategy-builder/node-types` test |
| Add / remove nodes | FIXED | palette buttons, Delete key / button; vitest |
| Connect nodes (typed ports) | FIXED | output ● → input ●; vitest connects cross → OR |
| Connection validation | FIXED | client `canConnect` (missing node, no output, unknown port, single input, duplicates); server stage 2 (`EDGE`) |
| Cycle detection | FIXED | client reachability check; server Kahn sort reports the nodes (`test_cycle_detection_and_self_loop`) |
| Type checking | FIXED | numeric vs bool ports (`TYPE`); vitest shows "type mismatch" alert |
| Save / reload graph | FIXED / CI-VERIFIED | `POST /strategy-builder/graphs`, `GET …/versions/{v}`; SQLite + PostgreSQL |
| Versioning | FIXED | every save = new immutable version per `graph_key`; v1 stays unchanged after v2 (test) |
| Compile + visible errors | FIXED | Compile button → backend; errors listed with code and node, failing nodes outlined (vitest `data-error`) |
| Publish as strategy | FIXED | `POST …/publish` → StrategyVersion `VISUAL`, `ANALYSIS_ONLY`, compiler version, graph hash, origin |

## 3. Safe compiler (§7.2)

| Requirement | Status | How |
|---|---|---|
| Graph → existing StrategyDefinition | FIXED | final gate `StrategyDefinition.model_validate` |
| Deterministic | PASS | indicator names from params, conditions sorted canonically; `test_compiler_is_deterministic_under_reordering` (10 shuffles incl. positions → identical definition and hashes) |
| No eval / exec / external code; Pine/MQL5 never run | PASS | `test_compiler_source_has_no_eval_or_exec` scans graph/mql5/nl/pine sources |
| Unsupported nodes rejected clearly | PASS | `UNSUPPORTED_NODE` ("python_eval", "pine_script" tests) |
| Schema validation | PASS | pydantic `GraphIn` (extra fields forbidden, scalar params only, id pattern, ≤200 nodes / ≤400 edges, `schema_version` 1) |
| Type validation | PASS | port types |
| Rule validation | PASS | missing inputs, entry/exit duplicates, constant-vs-constant, RSI vs constants outside 0–100, `UNREPRESENTABLE` nesting |
| Indicator dependency validation | PASS | only indicators reachable from an entry/exit are emitted; unused nodes → `UNUSED_NODE` warning; parameter ranges |
| Risk validation | PASS | exactly one Stop Loss required; Position Sizing can only be `risk_policy`; Risk Constraints must be ≤ the owner-**confirmed** policy (`test_risk_constraints_may_only_tighten_the_policy`, `test_compile_uses_the_confirmed_risk_policy`); without a confirmed policy a warning, never a default |
| Source version + compiler version | FIXED | `graph_sha256` (canonical, positions excluded), `definition_sha256`, `compiler_version = graph-compiler/1.0.0` stored on the graph version and on the published StrategyVersion; Pine saves record `pine-converter/1.1.0` + source hash |
| Representability limit | OPEN | rule schema = `(all of A) AND (any of B)`; deeper nesting rejected (#49) |
| Risk-constraint enforcement | PARTIAL | constraints are validated and stored in `origin`; the account risk engine (Increment 1) remains the enforcing authority |

## 4. Pine Script and MQL5 (§7.3)

| Item | Status | Evidence |
|---|---|---|
| Pine → DSL extended | FIXED | `pine-converter/1.1.0`: numeric `input.int/float/input` resolved and usable as lengths/constants; explicit reasons for request.security, history refs, `>=/<=/==/!=`, `not`, loops, user functions, var/varip, strategy.order, arrays/maps, plotting; `coverage` counts; `test_pine_inputs_and_explicit_unsupported_constructs` |
| No claim of full conversion | PASS | result stays `DRAFT`, `executed: false`, unsupported lines listed |
| MQL5 static analyzer / limited parser | FIXED | `mql5-analyzer/1.0.0`: tokenizer ignores comments/strings; reports `#import` (DLL vs .ex5), calls to imported functions, `#resource`, unsafe calls (WebRequest, sockets, files, process), order functions, unknown functions, `#include`, handlers, inputs, indicator hints; `conversion: NOT_SUPPORTED`, `executed: false`; size/binary/token limits; `test_mql5_static_analysis_reports_and_never_executes` |

## 5. Natural-language builder (§7.4)

| Requirement | Status | How |
|---|---|---|
| AI drafts from user text | FIXED (needs key) | `POST /strategy-builder/nl/draft`; 409 NOT_CONFIGURED without an AI provider key (OWNER DECISION / owner setting) |
| Draft passes the backend validator | PASS | `sanitize_and_validate` → `StrategyDefinition` |
| AI cannot change the risk policy | PASS | risk/sizing/leverage/account/order keys stripped and reported; endpoint never writes `risk_configurations`; test asserts 0 rows |
| AI cannot send orders | PASS | gateway has no tools; test asserts 0 orders; text placed in an untrusted envelope that cannot be closed early |
| Output not executed directly | PASS | `executed: false`, `ANALYSIS_ONLY` |
| Reviewable, saved version | FIXED | `save=true` creates a DRAFT strategy version `NATURAL_LANGUAGE` with `origin` (provider, model, removed fields, `review_required`) |
| Live AI provider run | NOT TESTED | no AI key configured; tested with a monkeypatched gateway |

## 6. Security tests

`test_validation_errors` (14 cases incl. eval/pine nodes, sizing override), `test_security_huge_graphs_injection_and_bad_payloads`
(201 nodes, 410 edges, non-dict payloads, extra keys, SQL-like ids, nested objects in params, code strings as numbers),
`test_cycle_detection_and_self_loop`, API 413 for > 400 kB graphs, MQL5 `#import`/DLL/WebRequest/FileOpen/binary/oversize,
NL envelope escape and deep-nesting payloads, eval/exec source scan.

## 7. Test counts and CI

* Increment 5 backend tests: 30 (4 re-run on PostgreSQL). Full backend SQLite 361 passed / 40 skipped; PostgreSQL 40 passed.
* Frontend vitest: 71 passed (4 new: graph model, canvas compile errors, save/version/publish, MQL5 report).
* CI run [51007134025](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51007134025) on `7fef221`: backend (SQLite + PostgreSQL), frontend and windows **success**; `evidence/inc05/CI_RUNS.md`.

## 8. Remaining / owner decisions

* #49 nested AND/OR needs rule schema v2 (engine + signal scan) — OPEN.
* NL builder needs the owner's AI provider key — owner setting (no provider chosen for him).
* #53 MQL5 → rules conversion is not offered (by design).
* Frontend canvas not exercised with a real mouse in WebView2 — NOT TESTED (component tests only).
