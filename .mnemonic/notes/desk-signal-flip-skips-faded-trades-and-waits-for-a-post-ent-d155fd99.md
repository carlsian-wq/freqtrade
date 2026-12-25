---
title: >-
  desk_signal_flip skips faded trades and waits for a post-entry candle; plans
  cap at pair exchange leverage
tags:
  - freqtrade
  - desk
  - signal-flip
  - risk-guard
  - leverage
  - super
lifecycle: permanent
createdAt: '2026-12-25T16:46:50.608Z'
updatedAt: '2026-12-25T18:48:12.407Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-25-08-10-pst-super-short-33-closed-32s--2338fb96
    type: related-to
  - id: desk-stale-never-ran-because-use-exit-signal-was-false-c8e68603
    type: related-to
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: dashboard-open-trades-table-fixed-column-order-and-profit-us-3a79fd8e
    type: related-to
  - id: trade-review-2026-12-25-09-48-pst-super-short-34-stopped-1r--92ee925b
    type: related-to
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
memoryVersion: 1
---
# Faded trades skip desk_signal_flip; exchange leverage cap

Fixed 2026-12-25 08:38 PST in freqtrade after SUPER short #33 closed 31.65 seconds after entry on a fade setup. Committed 2026-12-25 in `668d1f63c` (`Desk fixes: fade-aware signal flip, exchange leverage cap, journal v3`) and pushed to `origin/develop`. The freqtrade bot was not restarted; the running process must be restarted by the operator to load DeskStrategy changes.

## Decision and fixes

- Fade skip: DeskStrategy.fade_from_tag() parses fd=1 from the entry tag. custom_exit skips desk_signal_flip when fade_from_tag is true. Faded trades rely on the managed stop and other exits, not the flip.
- Full-candle delay: DeskStrategy._ema_flip(pair, trade, current_time) now requires trade.open_date_utc, a date column in the 5m frame, last candle open >= entry time, and last_open + 5m <= current_time. Missing timing fails closed. The pre-entry 16:05 UTC candle can no longer close a 16:09:41 UTC entry.
- Exchange leverage cap: new desk/exchange_limits.py posts {"type":"meta"} to <https://api.hyperliquid.xyz/info>, parses universe[].maxLeverage per coin, and caches for 1 hour (stale cache kept on refresh failure). Orchestrator.execute caps plan leverage at min(requested, exchange_max) before OrderPlan and risk evaluate, recomputes margin and risk at the capped leverage, journals requested_leverage and exchange_max_leverage on the risk row, and journal_trade_context logs the decision leverage. Missing cap rejects with `exchange max leverage unavailable for <pair>`. SUPER is 3x, PUMP/ZEC 10x, BTC 40x; all 42 watchlist pairs resolve.
- Committee prompt names the pair's exchange maximum; updated desk-committee.md, desk-executor.md, desk-trade-analysis SKILL.md, FT-OPERATIONS.md (+ regenerated FT-OPERATIONS.html), STARTUP.md, HANDOFF-NEW-OPERATOR.md, and CHANGELOG.md.

## Verification and outcomes

- Full desk test suite passed: 225 tests after the fade/leverage fix, then 226 tests after the journal v3 tests were added.
- Added tests/desk/test_exchange_limits.py; expanded test_strategy.py and test_orchestrator.py (fade skip, pre-entry candle blocked, incomplete/missing timing rejected, SUPER 5x capped to 3x with margin/risk recomputed, unknown cap rejected, lower request preserved, committee prompt, trade_context leverage).
- Rebuilt C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip with 65 files including desk/exchange_limits.py and tests/desk/test_exchange_limits.py; verified every entry matches the working tree.
- Each desk cycle is a new process, so the leverage cap activates without a bot restart. The strategy fade skip and candle delay activate only after a freqtrade bot restart.
- Session outcome: commit `668d1f63c` pushed 24 changed desk files plus 53 pending memory-note commits to `origin/develop`; working tree was clean afterward. The follow-up dashboard change was committed and pushed separately as `398b9b15f`.
