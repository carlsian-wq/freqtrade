---
title: >-
  Trade review 2026-12-25 21:15 PST: DYM short 38 closed on the fee BE lock at
  +0.10R
tags:
  - freqtrade
  - desk
  - trade-review
  - dym
  - be-lock
lifecycle: permanent
createdAt: '2026-12-26T05:16:43.359Z'
updatedAt: '2026-12-27T13:48:15.407Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
  - id: trade-review-2026-12-26-11-19-pst-avax-long-42-trailed-out-c-76b0e313
    type: related-to
  - id: trade-review-2026-12-26-15-46-pst-strk-long-44-be-locked-out-a2c737f8
    type: related-to
  - id: trade-review-2026-12-27-05-46-pst-overnight-trades-45-49-net-324e2ed9
    type: related-to
memoryVersion: 1
---
Report-only review of DYM short trade 38, dry run, rules v3. Window is this one round trip: opened 2026-12-26 02:15:50 UTC (2026-12-25 18:15 PST), closed 2026-12-26 05:08:57 UTC (21:08 PST), about 7 minutes before the 21:15 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle f0aa162dc576 (no close row yet), stop_events.jsonl, desk_state.json, and the DYM 1m archive through 05:08 UTC. Nothing was changed.

Headline: 1 short, net +1.193 USDC (close_profit +0.48%), price result +0.10R, stored peak +0.66R, MAE 0.05R, hold 2 hours 53 minutes, raw exit_reason trailing_stop_loss. The stop log shows a fee breakeven lock, not a trail. One win, so profit factor is not meaningful. Descriptive only.

Plan match: technician wanted a long in zone 0.00804-0.00809 with a 2.60% stop. Fade fd=1 flipped the side to short and mirrored the target to 0.00763. The fill was 0.0081, one tick above the zone. Stop, leverage, and margin matched the risk decision: stop 2.60%, leverage 3 which is also DYM's exchange maximum, margin 247.42 USDC, risk 19.30 USDC. The committee size hint again said about 990 USDC, the whole 10% envelope; the guard used one of four slots. trade_context, execute, risk, and the entry tag share cycle f0aa162dc576. Backtest stored 57 basket trades, win rate 42.1%, profit factor 1.35, expectancy +0.51%, max drawdown 0.55%, primary share 0.1579 (9 DYM trades). The backtest stage also stored walk-forward mixed and Monte Carlo P(profit) 79.2%. trade_context does not repeat those two objects. Sentiment was -0.3. Daily loss lock was off.

1R is 0.0002106 (0.0081 times 0.026). The only stop events are the initial stop at 0.0083106 and a be_lock at 03:56 UTC when peak was 0.57R. The lock price 0.00808866 is entry minus 0.09% fees minus the 0.05% cushion. The stop only tightened. Stored min_rate 0.00796 is peak 0.66R, still under the 0.7R trail arm, and there is no trail event. The database stop at the exit is 0.00808, the 0.00001 tick inside that lock, and the cover filled there. Freqtrade labels any tightened custom stop as trailing_stop_loss. That is the same label already seen on the XPL fee-lock exits, not a trail that armed early. No scale-out. Signal flip does not apply to a faded trade.

Forward path: the close refresh has run (archive last bar 05:08 UTC, no gap). That bar is a flat 0.00806 print, so it does not show the 0.00808 fill. There are no bars after the exit minute. The 30-minute horizon job is queued for 05:40:12 UTC (21:40 PST). The missing tail is not a permanent gap. The journal close row is not written yet.

Counterfactual: a trail is not available because peak never reached 0.7R. The fee lock gave back the move from +0.66R to about +0.10R, which is what that lock is for. A trail armed at 0.66R would have sat near 0.007996 and would have been hit on the way back, but that is not the current knob.

Anomaly pass: trade 38 made a small profit while following the rules-v3 fee lock. Not a logic bug. No change recommended.

Epoch: 2026-12-26 02:15-05:09 UTC, rules v3, count 1, net +1.193 USDC, one win, decision no change.
