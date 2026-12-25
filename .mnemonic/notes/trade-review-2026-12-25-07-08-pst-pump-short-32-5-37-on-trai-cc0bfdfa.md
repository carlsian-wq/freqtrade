---
title: 'Trade review 2026-12-25 07:08 PST: PUMP short 32 +5.37 on trail after BE lock'
tags:
  - freqtrade
  - desk
  - trade-review
  - pump
lifecycle: permanent
createdAt: '2026-12-25T15:09:14.164Z'
updatedAt: '2026-12-25T15:09:14.164Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
Single-trade review. Dry run, rules v2, fd=1. PUMP/USDC short 32 opened 2026-12-25 14:16:13 UTC (06:16 PST) at 0.003088, 240,928 coins, 3x, margin 248.00 USDC, tag desk:b2f59913d03b:sl=0.0150:fd=1. Closed 15:03:07 UTC (07:03 PST) at 0.003063, exit_reason trailing_stop_loss, realized +5.3655 USDC. Funding 0.0092. Hold 46m 54s. One R = 0.003088 * 0.015 = 0.00004632, about 11.16 USDC. Net about +0.48R.

Sources: tradesv3.dryrun.sqlite trade 32, orders 74-75; journal cycle b2f59913d03b; stop_events.jsonl lines 177-181; 1m PUMP parquet. The archive's last bar is 15:02 UTC, so the 15:03 exit minute is missing from the archive. The stored DB max_rate 0.003095 and the fill 0.003063 are above the final stop 0.00306272.

Desk at entry: technician long at 0.003086-0.003115, 1.5% stop, confidence 0.6; fade traded the short. Backtest 84 trades, PF 1.15, expectancy +0.15%, sentiment -0.5, committee agree 0.65 at 3x. Risk approved 247.995 USDC margin and 11.16 USDC risk, no violations, zero open positions. Fill 0.003088 at the bottom of the technician zone.

Stop path: initial 0.00313432 (entry *1.015). BE lock 14:40:26 UTC at peak 0.518R to 0.00308368 (entry* (1 - 0.0009 - 0.0005)). Trail armed 15:00:21 UTC at peak 0.734R: 0.00306774. Trail 15:02:16 peak 0.777R: 0.00306573. Trail 15:02:21 peak 0.842R: 0.00306272. Fill 0.003063 at 15:03:07 sits at that stop. Every move tightened. Peak from min_rate 0.003049 is 0.842R, below the 1.0R scale-out. MAE from max_rate 0.003095 is -0.151R. No anomaly. Epoch-001 stays open. Descriptive only (one trade).
