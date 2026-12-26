---
title: 'Trade review 2026-12-25 17:53 PST: ETH short 36 closed by desk_stale at -0.38R'
tags:
  - freqtrade
  - desk
  - trade-review
  - eth
  - desk_stale
lifecycle: permanent
createdAt: '2026-12-26T01:54:29.597Z'
updatedAt: '2026-12-26T13:53:16.391Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-stale-never-ran-because-use-exit-signal-was-false-c8e68603
    type: related-to
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
  - id: trade-review-2026-12-26-05-51-pst-xlm-long-39-and-super-long-e497968f
    type: related-to
memoryVersion: 1
---
Report-only review of ETH short trade 36, dry run, rules v3. Window is this one round trip: opened 2026-12-26 00:17:04 UTC (2026-12-25 16:17 PST), closed 2026-12-26 01:47:08 UTC (17:47 PST), about 6 minutes before the 17:53 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle be716c7a7655 (no close row yet), stop_events.jsonl, desk_state.json, and the ETH 1m archive through 01:48 UTC. Nothing was changed.

Headline: 1 short, net -6.347 USDC (close_profit -2.56%), price result -0.38R, stored peak +0.20R, MAE 0.54R, hold 90 minutes 4 seconds, exit desk_stale. One loss, so profit factor is 0. Descriptive only.

Plan match: technician wanted a long in zone 1587-1590 with a 1.10% stop. Fade fd=1 flipped the side to short and mirrored the target to 1567, keeping the same zone. The market fill was 1584, about 3 points (0.17R) below that zone, because the mark was already there when the market order went out. Stop, leverage, and margin matched the risk decision: stop 1.10%, leverage 5 (exchange max is 25, desk cap is 5), margin 247.96 USDC, risk 13.64 USDC. The fill stake was 247.96. The committee size hint again said about 992 USDC, the whole 10% envelope; the guard used one of four slots. trade_context, execute, risk, and the entry tag share cycle be716c7a7655. Backtest stored 96 trades, win rate 44.8%, profit factor 1.06, expectancy +0.04%, max drawdown 0.27%. Walk-forward, Monte Carlo, and primary_share are absent. Sentiment was +0.1, mixed. Daily loss lock was off (UTC day 2026-12-26, baseline 9,918).

Stale preconditions were met on the engine's stored peak. 1R is 17.424 (1584 times 0.011). Stored min_rate 1580.5 is +0.20R, under the 0.25R gate. Hold was 90 minutes 4 seconds, so the >= 90 minute gate was met. The only stop event is the initial stop at 1601.424, exactly 1R. It never moved, which is correct because peak never reached the 0.5R breakeven lock. The database stop at exit is still 1601.4. The cover filled at 1590.7, short of that stop. No scale-out. Signal flip is skipped because fd=1. The -10% guard absolute is 1615.6 (2% of price at 5x) and was not the working stop.

The 1m archive printed 1577.6 at 00:26 UTC, which would be +0.37R and would have blocked stale. The bot's min_rate never stored that wick. Dry-run updates min/max from the rate it polls, not from every 1m low. The exit followed the stored peak. Not a logic bug. If that wick had been stored, stale would have been blocked and the trade would still have been open at review time: the later high was 1593.4, still under the 1601.4 stop, and the exit price was already -0.38R.

Forward path: the close refresh has run (archive last bar 01:48 UTC, no gap). The only post-exit bar is 01:48, high 1592.2, close 1591.7. The 30-minute horizon job is queued for 02:18:22 UTC (18:18 PST). The missing tail is not a permanent gap. The journal close row is not written yet; sync_closes runs on the next desk cycle.

Anomaly pass: trade 36 lost money while following the rules-v3 stale rule. Not a logic bug. No change recommended. This is also evidence that desk_stale now fires after the use_exit_signal fix.

Epoch: 2026-12-26 00:17-01:47 UTC, rules v3, count 1, net -6.347 USDC, win rate 0, decision no change.
