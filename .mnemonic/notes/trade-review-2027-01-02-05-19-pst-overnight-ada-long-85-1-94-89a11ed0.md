---
title: >-
  Trade review 2027-01-02 05:19 PST: overnight ADA long #85 +1.94 USDC BE lock,
  v10 n=1
tags:
  - freqtrade
  - desk
  - trade-review
  - trade-85
  - epoch-001-v10
lifecycle: permanent
createdAt: '2027-01-02T13:21:24.604Z'
updatedAt: '2027-01-02T17:46:18.058Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-fix-2027-01-01-technician-1r-first-target-25-key-backte-16b9f339
    type: related-to
  - id: trade-review-2027-01-02-09-35-pst-sol-long-86-1-82-usdc-be-l-ed31a2fd
    type: related-to
  - id: trade-review-2027-01-02-09-45-pst-xrp-long-87-1-01-usdc-trai-373068f0
    type: related-to
memoryVersion: 1
---
# Trade review 2027-01-02 05:19 PST: overnight ADA long #85 +1.94 USDC BE lock, v10 n=1

## Window and sources

- Window: overnight 2027-01-02 00:00-06:00 PST (08:00-14:00 UTC). One closed round trip: trade #85. Trades #80-#84 closed daytime 2027-01-01 PST under v9 and are outside the window.
- Sources read only: `tradesv3.dryrun.sqlite` (trade 85, orders 185-186), active `user_data/desk/journal.jsonl` (cycle `0ee8a8c9cc40`, v10, all stage rows plus close row synced 13:03 UTC), archive v9 journal for exclusion check, `user_data/desk/stop_events.jsonl`, `desk_state.json` (day 2027-01-02, daily_locked false), `epochs/epoch-001.md`, and `user_data/data/archive/hyperliquid/1m/ADA.parquet` through 13:13 UTC.

## Headline metrics

- Trade #85 ADA/USDC:USDC LONG (faded from technician SHORT), fd=1, 5x, margin 248.344558 USDC, notional 1241.72279, amount 10549 ADA. Entered 2027-01-02 12:15:30.728 UTC (04:15:30 PST) at 0.11771; closed 12:36:42.582 UTC (04:36:42 PST) at 0.118, held 21m12s.
- 1R = open_rate *sl = 0.11771* 0.0064 = 0.000753344 per unit; 1R = 7.947 USDC (risk plan 7.9477).
- Net +1.94028284 USDC (+0.244R net; +0.781% on margin). Gross +3.05921; fees 1.118927 USDC; funding 0.0000. Peak +0.677R (0.11822 at 12:35), MAE -0.226R (0.11754 at 12:21); close gross +0.385R; peak-to-exit giveback 0.292R gross / 0.433R net.
- Win rate 1/1 (100%); profit factor undefined (no losing trades). Long/short split: 1 long, 0 short.

## Exit table

- trailing_stop_loss (desk BE lock only; no trail event): 1, net +1.9403 USDC, peak +0.677R, hold 21m12s.

## Plan, execution and engine agreement

- Technician SHORT (confidence 0.65) zone [0.11725, 0.11805], stop 0.0064, target 0.1165 (~1.53R from 0.11765 midpoint; v10 targets[0] >= 1R). Fade applied -> LONG, mirrored target 0.1188. Backtest 162 trades, win 31.5%, PF 1.083, Sharpe 1.862, WF stable, MC P(profit) 0.606, primary share 10.5%. Sentiment +0.7. Committee agree 0.6. Risk approved 5x, margin 248.365, risk_amount 7.9477, no violations; exchange max leverage 10.
- Live mark 0.11765, archive_age_min 0.5, zone_drift 0.0, fill 0.11771 (within zone, +0.05% vs live mark; no UNI #68 staleness pattern).
- Stop events: initial stop 0.11695666; be_lock at 12:34:36 UTC at peak 0.531R -> stop 0.1179925 (entry + 0.09% fees + 0.15% cushion; funding 0). No trail event: peak 0.677R < 0.7R trail arm. Exit at 0.11800 vs BE stop 0.1179925 (+0.0000075 = +0.01R, <1 tick; 12:36 1m bar low 0.11800). DB exit_reason trailing_stop_loss is Freqtrade's custom-stop label for the BE lock; dashboard maps it to BE lock when no trail event exists. Not a logic bug.
- Scale-out not reached (peak 0.677R < 1R); TP 7R not reached; no stale/max-hold/signal-flip conditions (held 21m, fd=1 disables flip). Net positive after fees and zero funding.

## Counterfactual (forward 30m, 12:37-13:06 UTC complete, 30 bars)

- Archive after close: low 0.11758 at 12:43 (-0.173R), high 0.11821 at 13:04 (+0.664R), 13:06 close 0.11812 (+0.544R gross), 13:13 close 0.11791 (+0.266R gross). Initial stop 0.11695666 (-1R) was not hit; target 0.1188 (+1.447R from fill) was not hit.
- Trail arm 0.7R never reached (stored peak 0.677R; forward high 0.664R), so trail width/ATR settings had no effect. Without the 0.5R BE lock, the trade would have remained open through the stored forward bars near +0.27R to +0.54R gross; realized BE-lock exit +0.385R gross was better than the 13:13 mark and avoided the 12:37 drop to 0.11775 (would have triggered the same BE stop).
- Forward 30m has no missing bars. Stored archive ends 13:13 UTC; minutes 13:14-13:18 were not yet stored at review time (tail can fill on a later refresh, not a permanent gap).

## Anomaly pass and epoch record

- Trade #85: no logic bug; followed technician/fade/backtest/sentiment/committee/risk/stop knobs. No red flags: level/plan match, within envelope, BE lock positive after fees, stop price/fill consistent with tick rounding, no scale-out abuse, no stale snapshot.
- Noted only: DB exit_reason `trailing_stop_loss` is the BE lock label (dashboard already displays "BE lock (trailing_stop_loss)") and committee size_hint narrative overstates per-slot margin (risk guard used 248.37 = 2.5% equity slot cap, actual risk 0.08% equity, well inside envelope).
- Epoch 001 v10 (opened 2027-01-01 PST): count n=1, PF n/a (no losers), win rate 100%, avg net +0.244R, net +1.9403 USDC. Descriptive only; review threshold is n=100 or 6 weeks. Decision: keep as is, no knob change.
- Recommendation: no change after Trade #85 analysis.
