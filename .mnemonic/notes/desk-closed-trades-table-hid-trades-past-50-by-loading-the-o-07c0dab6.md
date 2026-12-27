---
title: Desk closed-trades table hid trades past 50 by loading the oldest ids
tags:
  - freqtrade
  - desk
  - dashboard
  - closed-trades
  - order-by-id
lifecycle: permanent
createdAt: '2026-12-27T23:49:56.725Z'
updatedAt: '2026-12-27T23:49:59.510Z'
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

Fixed the same day in dashboard.py (order_by_id=False, trade id column, newest first) and in desk/orchestrator.py loss_cooldown (limit 50) and sync_closes (limit 100), which had the same oldest-first default. Archive watch already requested newest-first. A dashboard process started before the edit must rerun to show 51 and 52. No bot restart.
