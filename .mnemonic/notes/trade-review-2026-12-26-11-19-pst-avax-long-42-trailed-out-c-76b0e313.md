---
title: >-
  Trade review 2026-12-26 11:19 PST: AVAX long 42 trailed out cleanly at +0.55R
  net
tags:
  - freqtrade
  - desk
  - trade-review
  - avax
  - trail
lifecycle: permanent
createdAt: '2026-12-26T19:21:22.092Z'
updatedAt: '2026-12-27T13:48:14.877Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
  - id: trade-review-2026-12-26-15-46-pst-strk-long-44-be-locked-out-a2c737f8
    type: related-to
  - id: trade-review-2026-12-27-05-46-pst-overnight-trades-45-49-net-324e2ed9
    type: related-to
memoryVersion: 1
---
Report-only review of AVAX long trade 42, dry run, rules v3. Window is this one round trip: opened 2026-12-26 16:29:52 UTC (08:29 PST), closed 2026-12-26 18:57:12 UTC (10:57 PST), about 22 minutes before the 11:19 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle 1d2e6bfba295 plus close row on cycle 056e214d7cdd, stop_events.jsonl, desk_state.json, DeskStrategy.py, config exit_pricing, and the AVAX 1m archive through 19:00 UTC. Nothing was changed.

Headline: 1 faded long, net +5.290 USDC (close_profit +2.14% on margin), gross +5.934, fees 0.671, funding +0.026 stored and inside the net. Price result +0.615R gross and +0.548R net at the fill, stored peak +0.964R (max_rate 5.7741), stored MAE -0.084R (min_rate 5.6964), hold 2h 27m 20s. Exit reason trailing_stop_loss, which here is a real trail. One win, so profit factor is not meaningful.

Stop path: 1R = 5.7026 * 0.013 = 0.0741338 price or 9.6478 USDC. Initial stop 5.6284662 at 16:29:52. BE lock 5.71058364 at 18:04:21 when peak 0.517R, current 5.7409. Trail events at 18:05:31 (peak 0.738, stop 5.73139215), 18:25:16 (0.782, 5.7346773), 18:25:46 (0.826, 5.7378629), 18:38:31 (0.901, 5.7434377), 18:38:51 (0.958, 5.7476188). Each tightened. The last logged row is 5.7476188; stored max_rate 5.7741 gives final trail 5.74811655, rounded up to 5.7482, which is the DB stop and the fill. That final 0.0005 ratchet was under the event log's 0.05% dedupe threshold, so no row for it. Peak never reached 1.0R, so no scale-out; no stale/flip/TP/max-loss. Signal flip does not apply to fd=1.

Exit fill: order 97 sell market filled 18:57:12.579 at 5.7482. Config exit_pricing uses order book top-1 bid for a long exit, so the stop triggered on the bid at 5.7482 even though the trade-print 1m bars around 18:57 show 5.7526 and the 18:58 low 5.7514. The fill is exactly the stop tick, not a gap; the 4-decimal ROUND_UP precision made the stop 5.7482. No stop loosened and the last ratchet was at 18:38:51, 18 minutes before exit.

Plan match: technician wanted a short in zone 5.71-5.73 with a 1.30% stop in trend_down; fade fd=1 flipped it long with target 5.84. Fill 5.7026 was about 0.10R below the zone low. Stop 0.013, leverage 3, margin 247.38, risk 9.65 matched the risk approval; exchange max 10, envelope max 5; 0 positions before entry so 1 of 4. Backtest 147 trades, win rate 34.7%, PF 1.03, expectancy +0.029%, max DD 0.28%, Sharpe 0.74, avg duration 198 min, no WF/MC, primary_share null. Sentiment -0.4 (mildly negative). Committee agree at confidence 0.55, leverage 3; its size hint quoted the whole 10% envelope, and the guard used the 247.38 slot. Two later scan cycles (b681e7df0dc4 at 17:15, 40679aff8f6b at 18:21) skipped AVAX as already open, trade 42. trade_context shares cycle 1d2e6bfba295 with the entry tag; close row exists at 19:03:06 UTC on cycle 056e214d7cdd. Daily loss lock off.

Forward path: close refresh ran (manifest 19:03:06, archive last bar 19:00 UTC, no gap in manifest). Bars after the 18:57 exit: 18:58 5.7514-5.7515, 18:59 5.7515, 19:00 5.7538-5.7549 close 5.7549. The 30-minute horizon job is due 19:28:27 UTC (11:28 PST), not yet due; the forward 30m tail is incomplete and not a permanent gap.

Counterfactual: final trail distance was 0.45% of peak (0.02598) versus ATR 0.0077929, so trail_pct dominated by about 3.3x and the trail sat 0.026 below the 5.7741 peak. Repricing stored peak: 0.30% trail stop 5.75678 net about +6.41 USDC (+0.664R); ATR-only trail stop 5.76631 net about +7.65 (+0.792R); 0.60% stop 5.73946 net about +4.15 if hit and was not touched by 19:00. These are arithmetic on stored peak and bars, not fills. Exit at 5.7482 locked +0.548R net after giving back about 0.35R from the 0.964R peak.

Anomaly pass: trade 42 is a clean trail exit that followed the rules-v3 knobs. No loosening, fill at the stop price, fees/funding present, plan matches. Not a logic bug. No change recommended.

Epoch: 2026-12-26 16:29-18:57 UTC, rules v3, count 1, net +5.290 USDC, win rate 100%, decision no change.
