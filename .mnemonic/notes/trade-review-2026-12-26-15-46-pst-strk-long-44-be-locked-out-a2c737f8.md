---
title: 'Trade review 2026-12-26 15:46 PST: STRK long 44 BE-locked out at +0.04R net'
tags:
  - freqtrade
  - desk
  - trade-review
  - strk
  - be-lock
lifecycle: permanent
createdAt: '2026-12-26T23:47:07.559Z'
updatedAt: '2026-12-27T13:48:14.329Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
  - id: trade-review-2026-12-27-05-46-pst-overnight-trades-45-49-net-324e2ed9
    type: related-to
memoryVersion: 1
---
Report-only review of STRK long trade 44, dry run, rules v3. Window is this one round trip: opened 2026-12-26 22:20:39 UTC (14:20 PST), closed 2026-12-26 23:42:27 UTC (15:42 PST), about 4 minutes before the 15:46 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle be3802a9e03e, stop_events.jsonl, desk_state.json, DeskStrategy.py, config exit_pricing, funding-rate parquet, and the STRK 1m archive through 23:43 UTC. Nothing was changed. The journal close row was not written yet at review time (about 4.5 min after close; earlier closes landed 6-7 min later); the DB trade row is the source of record.

Headline: 1 faded long, net +0.332 USDC (close_profit +0.134% on margin), gross +0.974, fees 0.669, funding +0.026 stored inside the net. Price result +0.124R gross and +0.042R net at the fill, stored peak +0.650R (max_rate 0.06139), stored MAE -0.851R (min_rate 0.06042), hold 1h 21m 48s. Exit reason trailing_stop_loss, which here is Freqtrade's label for a tightened custom stop; the stop_events row is be_lock at 23:35:01. One win, so profit factor is not meaningful.

Stop path: 1R = 0.06097 *0.0106 = 0.000646282 price or 7.8708 USDC. Initial stop 0.060323718 at 22:20:39.730. BE lock 0.06105536 at 23:35:01.298 when peak 0.511R, current 0.0613, atr 0.000217857, prev_stop 0.060323718. That is entry*(1 + 0.0009 round-trip fee + 0.0005 buffer) = 0.06097*1.0014. Only one stop event after initial; stop tightened monotonically. Peak later reached 0.06139 = 0.650R, still below the 0.7R trail arm, so no trail event and no trail stop ever existed. Peak never reached 1.0R, so no scale-out. Stale not reached (81.8 min < 90 and peak >= 0.25), signal flip excluded for fd=1, no TP or max-loss.

Exit fill: order 99 sell market, order date 23:42:27.300, filled 23:42:27.528. Order price field 0.06106 (5dp ROUND_UP of 0.06105536), average fill 0.06105, DB stop_loss 0.06106, close_rate 0.06105. Fill is one tick (0.00001, 0.016%) below the rounded trigger and about half a tick below the unrounded rule stop. 1m archive around the exit: 23:41 0.06113-0.06121, 23:42 0.06103-0.06104, 23:43 0.06101 flat. Not a gap, no loosening; normal market-sell bid/spread fill. Last ratchet was 23:35:01, 7m26s before exit.

Plan match: technician wanted a short in zone 0.0605-0.0608 with a 1.06% stop in a trend_down regime (24h -3.47%), target 0.0593, confidence 0.66. Fade fd=1 flipped it long with target 0.0620. Fill 0.06097 was 0.00017 above the zone top; stop 0.0106, leverage 3, margin 247.51 USDC, risk 7.87 USDC matched the risk approval (no violations). Exchange max 5x, envelope max 5x; 0 positions open before entry so 1 of 4, 1 long. Equity 9900.38. Backtest 157 trades, win rate 31.2%, PF 1.102, expectancy +0.0799%, max DD 0.359%, Sharpe 2.12, avg duration 159 min, low_sample false, primary_share null. Sentiment -0.4 (mixed/bearish; headline risks include 127M STRK unlock). Committee agree at confidence 0.55, leverage 3. Its size hint cited the 10% equity envelope (~990 margin), guard used the 247.51 slot. Committee narrative said liquidation ~33% away; DB liquidation_price 0.04595 is ~24.6% below entry, still far outside the 1.06% stop and no effect on approvals. Cycle be3802a9e03e matches the entry tag and trade_context. Later scan cycle 8b078f754bbe at 23:12 skipped STRK as already open trade 44. Daily loss lock off; day_start_equity 9918.4596302.

Forward path: close refresh ran (manifest 23:44:04 UTC, added 42 rows, last bar 23:43 UTC, gap_minutes null). Post-exit bars so far: 23:43 only at 0.06101. Horizon refresh job due 2026-12-27 00:13:42 UTC (16:13:42 PST), not yet due; the 30m tail is incomplete, not a permanent gap.

Counterfactual: stored peak 0.650R never reached the 0.7R trail arm. Repricing the BE-lock cushion at one tick below the tick-rounded trigger: 0 cushion (fees only 0.09%) stop 0.06103, fill ~0.06102, net about -0.033 USDC (-0.004R, a fee-line scratch); current 0.0005 cushion fill 0.06105, net +0.332 (+0.042R); 0.0015 cushion stop 0.06112, fill ~0.06111, net about +1.062 (+0.135R). So the 0.05% buffer turned a scratch into small green. Sensitivity if trail_arm were 0.6R at the same stored peak: 0.45% trail distance 0.00027626 dominates ATR 0.00021786, stop 0.06111-0.06112, net about +1.062 (+0.135R); ATR-only 0.00021786 stop 0.06117, net about +1.793 (+0.228R). All arithmetic on stored peak and bars, not fills. Forward 1m path after exit is too short (one bar) to test whether the initial stop 0.06032 would have been hit; horizon refresh due 00:13:42 UTC.

Anomaly pass: trade 44 is a BE-lock exit that followed the rules-v3 knobs. DB exit_reason trailing_stop_loss is the known label quirk for any tightened custom stop; stop_events says be_lock and peak 0.650R < 0.7R trail arm. Stop only tightened, fill one tick through the rounded trigger inside the 23:42 bar, fees and funding present, plan matched. Not a logic bug; no change recommended. Operator previously chose to keep the BE cushion at 0.0005.

Epoch: 2026-12-26 22:20-23:42 UTC, rules v3, count 1, net +0.332 USDC, win rate 100%, decision no change.
