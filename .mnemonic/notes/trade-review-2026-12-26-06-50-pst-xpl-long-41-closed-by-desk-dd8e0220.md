---
title: 'Trade review 2026-12-26 06:50 PST: XPL long 41 closed by desk_stale at -0.02R'
tags:
  - freqtrade
  - desk
  - trade-review
  - xpl
  - desk_stale
lifecycle: permanent
createdAt: '2026-12-26T14:50:56.964Z'
updatedAt: '2026-12-26T14:50:59.719Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-26-05-51-pst-xlm-long-39-and-super-long-e497968f
    type: related-to
memoryVersion: 1
---
Report-only review of XPL long trade 41, dry run, rules v3. Window is this one round trip: opened 2026-12-26 13:17:42 UTC (05:17 PST), closed 2026-12-26 14:47:47 UTC (06:47 PST), about 3 minutes before the 06:50 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle bc45705d0825 (no close row yet), stop_events.jsonl, desk_state.json, and the XPL 1m archive through 14:47 UTC. Nothing was changed.

Headline: 1 long, net -0.954 USDC (close_profit -0.39%), price result -0.02R, stored peak +0.04R, MAE 0.18R, hold 90 minutes 4 seconds, exit desk_stale. One loss, so profit factor is 0. Descriptive only. Fees are 0.111 open and 0.334 close. Funding stored -0.009 is already inside the net.

Plan match: technician wanted a short in zone 0.0240-0.0241 with a 2.40% stop, in a trend_down tape at the 24h low. Fade fd=1 flipped it long and mirrored the target to 0.02464. The fill was 0.024138, about 0.07R above the zone. Stop 2.40%, leverage 3 (exchange max is 5), margin 247.41 USDC, risk 17.81 USDC. The committee size hint quoted the full 10% margin envelope and about 72 USDC of risk; the guard used one of four slots. trade_context shares cycle bc45705d0825 with the entry tag. Backtest stored 96 trades, win rate 45.8%, profit factor 1.21, expectancy +0.25%, max drawdown 0.37%. Walk-forward, Monte Carlo, and primary_share are absent. Sentiment was -0.5, and the headlines are about Plasma unlocks and a selloff, so the score was against the long. The committee still agreed at confidence 0.62 because the fade is the desk default. Daily loss lock was off.

1R is 0.000579 (0.024138 times 0.024). The only stop event is the initial stop at 0.02355869, the tag stop. The database stop stayed at 0.023559. The -10% guard price is 0.023334. Peak never reached 0.5R, so there was no breakeven lock, trail, or scale-out. Signal flip does not apply to a faded trade. Hold was past 90 minutes and peak was 0.04R, under the 0.25R gate, so stale was allowed. The archive high and low during the trade, 0.024163 and 0.02404, match the stored extremes closely enough that the gate would still have passed.

Forward path: the close refresh has run (archive last bar 14:47 UTC, no gap). That bar is 0.024131-0.024132, next to the 0.024129 fill. There are no bars after the exit minute. The 30-minute horizon job is queued for 15:19:01 UTC (07:19 PST). The missing tail is not a permanent gap. The journal close row is not written yet.

Anomaly pass: trade 41 lost a small amount, mostly fees, while following the rules-v3 stale rule. Not a logic bug. No change recommended.

Epoch: 2026-12-26 13:17-14:48 UTC, rules v3, count 1, net -0.954 USDC, win rate 0, decision no change.
