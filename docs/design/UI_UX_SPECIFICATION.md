# UI/UX Specification

## Layout
Floating glass Sidebar (240 / 72 px, persisted, auto-collapsed ≤1100 px, drawer ≤767 px) · glass Topbar (search/⌘K, DEMO/LIVE, MT5, API status, account selector, emergency, notifications, language, theme, user menu) · Workspace (responsive grids) · glass Status bar (backend, DB, MT5, data, AI, glass engine, last update, local time + UTC; hidden on mobile).

## Pages (17 + onboarding) — all implemented, none placeholder
Dashboard, Markets, Advanced Chart, Trading Desk, Trade Management, Risk, Strategies, Strategy Builder, Backtest Lab, AI Center, News & Calendar, Accounts & Portfolio, Deposits & Withdrawals, Analytics, Notifications, System Health, Settings, Onboarding wizard. Screenshots: `docs/evidence/screenshots/`.

## Behaviour rules
- Every control has an effect or explains why it has none (FutureButton toast, `disabledReason` tooltip).
- DEMO badge on every card/page that shows mock data; chart overlays show "DEMO DATA".
- Trading submit, backtest run, AI send: visibly disabled/declined with reasons.
- Performance metrics of strategies show "—" until a real backtest exists.
- Risk limits start empty; saving never unlocks trading.

## Accessibility (target WCAG 2.2 AA)
Skip link, landmarks (nav/header/main/footer), visible focus ring, keyboard tabs/menus/palette, modal focus trap, aria-sort on tables, role=status/alert on state views, aria-live toasts, contrast tests. Not yet done: full screen-reader audit with NVDA (Phase 1).

## Tested viewports
Desktop 1920×1080, 1440×900, 1366×768, 1024×768; web 768 and 390 px. Automated check reported no horizontal overflow on any captured page.
