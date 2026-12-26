---
title: >-
  Trade review 2026-12-26 05:51 PST: XLM long 39 and SUPER long 40 both closed
  by desk_stale
tags:
  - freqtrade
  - desk
  - trade-review
  - xlm
  - super
  - desk_stale
lifecycle: permanent
createdAt: '2026-12-26T13:53:12.130Z'
updatedAt: '2026-12-26T14:50:59.719Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-25-17-53-pst-eth-short-36-closed-by-des-d488420f
    type: related-to
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
  - id: trade-review-2026-12-26-06-50-pst-xpl-long-41-closed-by-desk-dd8e0220
    type: related-to
memoryVersion: 1
---
Report-only review of two rules-v3 faded longs that closed overnight, dry run. Window 2026-12-26 08:15-11:51 UTC (00:15-03:51 PST). Sources: tradesv3.dryrun.sqlite and orders, journal cycles 2bd83b917126 and 8ede5ea5a1cd plus the later close rows, stop_events.jsonl, desk_state.json, and the XLM and SUPER 1m archives through 13:03 and 13:05 UTC. Nothing was changed.

Scorecard, both fd=1 longs: count 2, net -1.626 USDC, win rate 50%, profit factor 0.06, fees about 0.891, net funding cost about 0.100, average price result about -0.02R. Both exits are desk_stale at 90 minutes with peak under 0.25R. Descriptive only.

Trade 39 XLM long. Opened 08:15:54 UTC at 0.11495 inside zone 0.11493-0.11514, closed 09:45:58 UTC at 0.11507, net +0.105 USDC, price +0.04R, peak +0.09R, MAE 0.01R. Technician wanted the short; fade flipped it long with target 0.11817. Stop 2.70%, leverage 3 (exchange max 5), margin 247.45, risk 20.04. The committee prose mentions a 5x liquidation distance, but the decision and the fill are 3x. 1R is 0.003104. The only stop event is the initial stop at 0.111846, which matches the tag. Hold was 90 minutes 3 seconds and peak was 0.09R, so stale was allowed. The 30-minute path after the exit fell to 0.11446, about 0.20R against the closed long, and never approached 0.11817. The close refresh and the horizon are both in the archive.

Trade 40 SUPER long. Opened 10:20:30 UTC at 0.098168, which is about 0.28R above the faded zone 0.0972-0.0976, closed 11:50:33 UTC at 0.098014, net -1.731 USDC, price -0.08R, stored peak +0.11R, MAE 0.29R. Technician wanted the short in a trend_down tape; fade flipped it long with target 0.0994. Stop 2.05%, leverage 3 which is also SUPER's exchange maximum, margin 247.45, risk 15.22. 1R is 0.002012. The only stop event is the initial stop at 0.096156. Hold was 90 minutes 3 seconds and stored peak was 0.11R. The 1m high during the trade was 0.098551, about 0.19R, still under the 0.25R stale gate. The 30-minute path after the exit reached 0.099537, through the 0.0994 target, about 0.76R above the exit, and was still about 0.44R above the exit at 12:21 UTC. That is the time stop leaving a later move, not a missed precondition.

Both trade_context rows share the execute cycle id. Close rows exist, joined by trade id. Stops never moved and never loosened. No breakeven lock, trail, or scale-out, because neither peak reached 0.5R. Signal flip does not apply to fd=1. Daily loss lock was off.

Anomaly pass: neither trade is a logic bug. XLM followed stale and the next 30 minutes went against the long. SUPER followed stale and the next 30 minutes reached the faded target. No change recommended.

Epoch: 2026-12-26 08:15-11:51 UTC, rules v3, count 2, net -1.626 USDC, profit factor 0.06, win rate 50%, decision no change.
