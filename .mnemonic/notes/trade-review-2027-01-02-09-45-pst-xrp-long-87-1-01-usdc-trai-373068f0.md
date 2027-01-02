---
title: >-
  Trade review 2027-01-02 09:45 PST: XRP long #87 +1.01 USDC, trail armed but BE
  lock effective, v10 n=3
tags:
  - freqtrade
  - desk
  - trade-review
  - trade-87
  - epoch-001-v10
lifecycle: permanent
createdAt: '2027-01-02T17:46:16.848Z'
updatedAt: '2027-01-02T17:46:34.804Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2027-01-02-09-35-pst-sol-long-86-1-82-usdc-be-l-ed31a2fd
    type: related-to
  - id: trade-review-2027-01-02-05-19-pst-overnight-ada-long-85-1-94-89a11ed0
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
memoryVersion: 1
---
# Trade review 2027-01-02 09:45 PST: XRP long #87 +1.01 USDC, trail armed but BE lock effective, v10 n=3

## Window and sources

- Single-trade window: Trade #87 closed 2027-01-02 17:40:12 UTC (09:40:12 PST), Freqtrade dry run.
- Read only: tradesv3.dryrun.sqlite (trade 87, orders 188/190, no custom data), active user_data/desk/journal.jsonl (v10 cycle 0a06e3b2e601, through trade_context at 17:17:33 UTC; close row not yet appended at 17:45 UTC), stop_events.jsonl, desk_state.json (day 2027-01-02, daily_locked false), epochs/epoch-001.md, user_data/data/archive/hyperliquid/1m/XRP.parquet through 17:41 UTC, and user_data/logs/desk-bot.log exit detection lines. Active journal is v10; v9 archive covers trades #80-#84 only.

## Headline metrics

- XRP/USDC:USDC LONG (faded from technician SHORT, fd=1), 3x, margin 248.3965 USDC, notional 745.1895, amount 1045 XRP.
- Opened 2027-01-02 17:17:33.364 UTC (09:17:33 PST) at 0.7131; closed 17:40:12.742 UTC (09:40:12 PST) at 0.71471; held 22m39s.
- 1R = open_rate *sl = 0.7131* 0.0056 = 0.00399336 per XRP; 1R = 4.1730612 USDC actual (plan risk 4.17334529).
- Net +1.01102235 USDC (+0.2423R net actual; +0.407% on margin). Gross +1.68245; fees 0.67142765 (gross-net; logged open 0.33534 + close 0.33609); funding 0.0000.
- Peak +0.724R (max_rate 0.71599); MAE -0.098R (min_rate 0.71271); close gross +0.403R; peak-to-exit giveback 0.321R gross / 0.481R net.
- Win rate 1/1 (100%); profit factor undefined (no losing trade). Long/short split: 1 long, 0 short.

## Exit table

- trailing_stop_loss (managed stop; trail armed at 0.7R, effective stop BE lock floor): 1, net +1.0110 USDC, peak +0.724R, hold 22m39s.

## Plan, execution and stop path

- Technician SHORT confidence 0.7, entry zone \[0.711, 0.715], stop 0.0056, target 0.708 (\~1.25R from 0.713 midpoint, v10 >=1R). Fade applied -> LONG, target 0.718 (1.227R from fill, 1.252R from midpoint).
- Backtest 173 trades, win 36.4%, PF 1.353, expectancy +0.001437, max DD 0.00193, Sharpe 7.256, low_sample false, primary share 5.2% (XRP 9 trades). Walk-forward consistency 0.5, verdict mixed (gate rejects only fragile); MC P(profit) 0.922, verdict robust. Gate pass (PF>=1, Sharpe>0, MC>=0.6).
- Sentiment -0.2; committee agree confidence 0.6 (fade edge despite mild negative sentiment); account equity 9936.54, 1 open long (SOL #86), open margin 248.31. Committee size_hint narrative suggested clipping to \~2.2k notional, but risk guard applied standard slot margin 248.4134 (2.5% equity margin), risk_amount 4.17334529, 3x leverage, no violations; exchange max 20x.
- Pre-execute refresh 17:17:32 UTC: last closed 1m bar 17:16:00 UTC; live mark 0.71246, archive age 0.5 min, zone drift 0.0. Fill 0.7131 inside zone (+0.09% vs live mark), side long matches faded side, leverage 3x, margin 248.3965 vs approved 248.4134, stop tag 0.0056.
- Initial stop 0.70910664. No separate be_lock row. At 17:38:31.382 UTC one stop-change event labeled trail: peak 0.724R (0.71599) crossed 0.7R trail arm, current_rate 0.71599, ATR 0.001640714, prev stop 0.70910664, new stop 0.71481144. That stop equals the 0.5R BE lock (entry *(1 + 0.0009 fee + 0.0015 cushion) = 0.71481144). Trail candidate = 0.71599 - max(0.0045*0.71599, ATR 0.001640714) = 0.712768045, looser than BE lock; max candidate was BE lock 0.71481144. Effective stop was therefore the BE lock floor, with trail armed but non-binding. Event classification is peak-based, so the single row is labeled trail; dashboard shows trailing_stop_loss/trail armed.
- Exit: log detected trailing_stop_loss at 17:40:11.379 UTC; sell market order filled 17:40:12.742 at 0.71471. Fill is 0.00010144 below raw stop 0.71481144 (-0.0254R; 0.0142% of price; 10.1 ticks) and 0.00011 below DB rounded stop 0.71482 (-0.0275R). 17:40 1m bar high 0.71483 / low 0.71432 traded through the stop, and the fill is inside the bar; overshoot is well inside the 0.15% BE cushion. Stop never loosened; net BE-lock exit positive after fees.
- No scale-out (peak 0.724R < 1R), no 7R TP, no stale/max-hold/signal-flip (fd=1 disables flip; held 22m39s), no max-loss/LTF reversion.

## Counterfactual and missing data

- Stored peak 0.724R: 0.7R trail candidate 0.712768 (-0.08R from entry) is below BE lock 0.71481144, so changing trail arm to 0.5R/0.7R or removing trail leaves the same effective BE stop. Removing BE lock would leave a looser trail stop at -0.08R that would not trigger on the stored 17:40 bar low (0.71432); a tighter trail would need distance <0.00118 (\~0.165% of price), which requires a lower trail_pct because the 0.45% floor dominates any ATR multiple here.
- Forward 30-minute horizon 17:41-18:10 UTC (09:41-10:10 PST): only 1/30 bars stored at review time. 17:41 bar O 0.71423 H 0.71423 L 0.71391 C 0.71391 (close +0.203R gross vs entry, -0.200R vs exit fill). Bars 17:42-18:10 UTC missing; second archive-watch refresh due about 30 minutes after close (\~18:10 UTC) can still fill them; pending, not a permanent gap.
- Initial stop 0.70910664 and target 0.718 were not reached during the held trade.

## Anomaly pass and epoch record

- Trade #87: no logic bug; strategy followed all v10 knobs (fresh snapshot, fill inside zone near mark, faded side, leverage within 5x envelope, margin 2.5% equity slot, barrier/stop only moved up, BE lock positive after fees, fees/funding recorded, execute row matches DB trade).
- Non-bug observations: (1) stop-market fill 10.1 ticks / 0.0254R below stop, inside bar and 0.15% cushion; (2) single stop event labeled trail because peak 0.724R >=0.7R, though stop value equals BE lock because trail candidate was looser; no be_lock row; (3) journal close row for #87 not yet appended at review time (periodic sync pending); (4) committee size_hint narrative overstates clip vs risk guard's standard slot sizing; actual trade inside envelope.
- Epoch 001 v10 cumulative through #87: n=3 valid closed round trips (#85, #86, #87), all faded longs and winners; win rate 100% (3/3); PF n/a (zero gross loss); net +4.77154387 USDC; avg net R +0.241R; max drawdown 0.000R; avg peak-to-exit giveback 0.272R gross / 0.421R net. n=3 <30, descriptive only; review threshold n=100 or 6 weeks. Decision: keep as is, no knob change.
- Recommendation: no change after Trade #87 analysis.
