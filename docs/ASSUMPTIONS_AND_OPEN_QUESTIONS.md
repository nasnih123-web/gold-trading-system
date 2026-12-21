# Assumptions & Open Questions

## Assumptions made
1. Light-theme gold/teal/warn were darkened to meet WCAG AA (owner colours failed 4.5:1). Revert if the owner prefers the exact palette over AA.
2. Numbers are always shown with Latin digits and LTR direction, even in Persian, for unambiguous financial reading. Dates use the Persian calendar in FA.
3. Trading desk estimates assume a 100 oz contract and 1:100 leverage **for illustration only**; labelled as such.
4. HashRouter is used so the same build runs inside Tauri and from static hosting.
5. Phase 0 installer relies on a system Python for the backend.

## Open questions for the owner
1. Broker and country of account (needs XAUUSD micro lots, low minimum deposit).
2. Which Iranian trading platform / data provider, if any has a legitimate API.
3. Risk policy values (risk per trade, daily/weekly/monthly limits, max DD, leverage).
4. Exact light palette: AA-adjusted (current) or original?
5. Preferred database distribution for end users (portable PostgreSQL vs. installer).
6. Telegram: personal bot only, or channel broadcasting?
