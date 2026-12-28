---
title: >-
  Desk closed-trades table hid trades past 50, then went blank on the stale
  client
tags:
  - freqtrade
  - desk
  - dashboard
  - closed-trades
  - order-by-id
lifecycle: permanent
createdAt: '2026-12-27T23:49:56.725Z'
updatedAt: '2026-12-28T00:36:29.234Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-27-strk-long-51-and-super-long-52-23-97-f3d90634
    type: related-to
memoryVersion: 1
---
The Streamlit closed-trades table on port 8510 was not missing trades 51 and 52 from the database. The sidebar limit (default 50) called FreqtradeAPI.trades with the client default order_by_id=True, which is ascending trade id, so the bot returned trades 1-50 and the newest closes never reached the grid. Confirmed 2026-12-27 against the live dry-run API: oldest 50 ended at id 50; newest-first began 52, 51, 50. The v5 entry guard did not cause it.

## Fix

Committed and pushed as a7c04231c on origin/develop ("Load newest closed trades consistently").

- dashboard.py asks for order_by_id=False, shows the trade id, and names the dataframe. loss_cooldown (limit 50) and sync_closes (limit 100) in desk/orchestrator.py use the same newest-first order. Archive watch already did.
- Tests: tests/desk/test_dashboard_view.py checks the id column; tests/desk/test_orchestrator.py asserts sync_closes and loss_cooldown pass order_by_id=False. pytest on those two files was 72 passed.
- A headless dashboard on port 8765 previewed row 52 SUPER, 51 STRK, 50 KAITO before that process was stopped.

## Blank table after the first fix

The dashboard process on port 8510 had been running since 2026-12-24 13:33 PST. desk/ft_api.py only gained order_by_id on 2026-12-25 10:49 PST. Streamlit reran dashboard.py but kept the already-imported client, so trades(..., order_by_id=False) raised TypeError.\_safe swallowed it and the Closed trades tab said "No closed trades yet."

\_recent_closed catches that TypeError, calls the old trades() (server default, up to 500 oldest rows), sorts by close_date descending, and applies the slider. Other failures use st.error instead of an empty table. After the file reload, the live page at <http://localhost:8510> showed ids 52, 51, 50, 49, 45. No bot restart.

## Handoff zip

Rebuilt C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip in place at 2026-12-27 16:01 PST. 71 entries, desk-handoff/ prefix, zip test passed, 257111 bytes. Includes the current dashboard.py (\_recent_closed), dashboard_view.py, orchestrator.py, the two tests, FT-OPERATIONS.md/html, and CHANGELOG.md. No secrets, journal, or trade database.

## Live confirmation

Cycle 4c3d542ea199 at 2026-12-28 00:12:07Z (16:12 PST) is the first blocked agree after the newest-first cooldown fix. The committee agreed a faded SUPER long at confidence 0.70, 3x, stop 0.87%. Risk approved margin 247.33 USDC, then the next row is risk/blocked: loss cooldown SUPER/USDC:USDC long closed 2026-12-27 23:26 at -12.00. That is trade 52, 46 minutes earlier, inside the 60-minute window. No execute row followed. The old oldest-50 read would not have seen trade 52. The scheduled cycle runs a fresh process, so it loaded order_by_id=False without a bot restart.
