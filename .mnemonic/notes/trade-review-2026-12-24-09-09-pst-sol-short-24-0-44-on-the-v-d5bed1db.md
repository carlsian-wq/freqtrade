---
title: 'Trade review 2026-12-24 09:09 PST: SOL short #24 +0.44 on the v2 BE lock'
tags:
  - freqtrade
  - desk
  - trade-review
  - sol
lifecycle: permanent
createdAt: '2026-12-24T17:09:53.359Z'
updatedAt: '2026-12-24T17:09:53.359Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
SOL/USDC short #24 (dry run, rules v2) closed +0.435 USDC at 2026-12-24 17:07:47 UTC (09:07 PST). Opened 16:12:43 UTC (08:12 PST). Hold 55 minutes. Tag desk:e732342f3fd3:sl=0.0084:fd=1. Sources: tradesv3.dryrun.sqlite, stop_events.jsonl, active journal cycle e732342f3fd3. One trade, descriptive only. Epoch-001 stays open.

Technician said long. Fade traded short. Committee agreed at 0.60 confidence, 5x, stop 0.84%. Backtest 110 trades, profit factor 1.10, expectancy +0.00056, not a low sample. Sentiment score 0.65. Risk approved margin 248.87 and risk 10.45 with no violations. The fill matched that: 20.19 SOL at 61.618, margin 248.81, one entry and one full exit.

Initial stop 62.1355912 is entry times 1.0084. BE lock at peak 0.545R moved it to 61.5317348, which is entry times (1 - 0.0009 - 0.0005). The stop only tightened. Final low 61.3 is 0.61R, under the 0.7R trail arm, and there is no trail event. Freqtrade labeled the exit trailing_stop_loss. The fill 61.541 is 0.015% through the BE lock and still net positive. 1R is 0.5176 in price, about 10.45 USDC gross. Price R at the fill is +0.15R. Net after fees is +0.04R.

Not a bug. No scale-out (peak under 1R). Stale did not apply (55 minutes). No close journal row yet because sync_closes had not run in the two minutes after the fill. No knob change.
