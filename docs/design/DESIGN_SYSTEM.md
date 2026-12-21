# Design System — "Premium Financial Trading Workstation · Liquid Glass"

Source: `frontend/src/design-system/` (tokens.css, global.css, ui.tsx, glass.tsx, menu.tsx, toast.tsx, chart.tsx).

## Tokens
| Token | Dark Graphite | Light Pearl | Note |
|---|---|---|---|
| --bg | #0B1017 | #F2F4F7 | |
| --surface | #121A24 | #FFFFFF | |
| --surface-2 (elevated) | #1A2532 | #F8F9FB | |
| --gold | #D5B461 | **#86692E** | owner spec #987B3B measured 4.0:1 on white → darkened for AA |
| --teal | #55C8BD | **#1E7F79** | spec #238F88 = 3.9:1 → darkened |
| --pos | #27B681 | #16865F | |
| --neg | #E56870 | #C84953 | |
| --warn | #E4AD58 | **#965E0F** | |
| --text-3 / neutral | #8291A4 | #5F6C7D | |

Contrast is enforced by `frontend/tests/contrast.test.ts` (all text tokens ≥ 4.5:1 on surface, both themes).

## Typography
Vazirmatn (FA, OFL-1.1) and Inter (EN, OFL-1.1), self-hosted via @fontsource (no CDN). Scale: 11 / 12.5 / 14 / 15 / 18 / 22 / 28 px. Financial numbers use `.num`: tabular numerals, Latin digits, `direction:ltr; unicode-bidi:isolate` so signs and decimals never reorder inside RTL text.

## Components
Button (primary/secondary/ghost/danger/buy/sell, `disabledReason` → tooltip), FutureButton (always explains "next phase"), Badge, DemoBadge, Card, Stat, Segmented, Tabs (arrow keys, RTL-aware), DataTable (sort, aria-sort, pagination), StateView (loading/empty/error/disconnected/stale/offline/locked/future), Notice, Field, Switch, Modal (focus trap, Esc, focus restore), Menu (GlassMenu or accessible fallback), Toast, EChart.

## Material rules
Glass only for floating chrome: sidebar, topbar, status bar, chart toolbar, menus, modals, command palette, toasts, onboarding. Opaque surfaces for charts, prices, tables, P&L, forms and dense text.

## Motion
Page enter 360 ms, pop-in 220 ms, hover/press 120–150 ms, `cubic-bezier(.2,.8,.2,1)`. No continuous animation except the "checking" status dot. `prefers-reduced-motion` and the in-app Reduced Motion switch both cut durations to 1 ms; the glass scene receives `motion="reduced"`.
