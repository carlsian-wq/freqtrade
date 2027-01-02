---
title: 'Trade review 2027-01-02 09:35 PST: SOL long #86 +1.82 USDC BE lock, v10 n=2'
tags:
  - freqtrade
  - desk
  - trade-review
  - trade-86
  - epoch-001-v10
lifecycle: permanent
createdAt: '2027-01-02T17:36:23.314Z'
updatedAt: '2027-01-02T17:46:17.468Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2027-01-02-05-19-pst-overnight-ada-long-85-1-94-89a11ed0
    type: related-to
  - id: desk-fix-2027-01-01-technician-1r-first-target-25-key-backte-16b9f339
    type: related-to
  - id: trade-review-2027-01-02-09-45-pst-xrp-long-87-1-01-usdc-trai-373068f0
    type: related-to
memoryVersion: 1
---
# Trade review 2027-01-02 09:35 PST: SOL long #86 +1.82 USDC BE lock, v10 n=2

## Window and sources

- Single-trade window: Trade #86 closed 2027-01-02 17:33:57 UTC (09:33:57 PST), in Freqtrade dry run.
- Read only: `tradesv3.dryrun.sqlite` (trade 86, orders 187/189, no custom data), active `user_data/desk/journal.jsonl` (v10 cycle `826c24ecc49d` technician through trade_context), `stop_events.jsonl`, `desk_state.json` (day 2027-01-02, daily_locked false), epoch-001.md, and `user_data/data/archive/hyperliquid/1m/SOL.parquet`. Journal close row for #86 was not yet written at review time (next sync_closes should append it). SOL archive ended 17:11 UTC (before entry 17:12:47), so trade-window and forward 1m bars were not yet stored; archive-watch post-close and 30-minute refreshes can still fill them.

## Headline metrics

- Pair: SOL/USDC:USDC LONG (faded from technician SHORT, fd=1), 5x, margin 248.30862 USDC, notional 1241.5431, amount 21.77 SOL.
- Opened 2027-01-02 17:12:47.983 UTC (09:12:47 PST) at 57.03; closed 17:33:57.592 UTC (09:33:57 PST) at 57.165; held 21m10s.
- 1R = open_rate *sl = 57.03* 0.0062 = 0.353586 per SOL; 1R = 7.69756722 USDC actual (risk plan 7.70082414).
- Net +1.82023868 USDC (+0.2365R net actual; +0.733% on margin). Gross +2.93895; fees 1.11871132; funding 0.0000.
- Peak +0.585R (max_rate 57.237); MAE -0.156R (min_rate 56.975); close gross +0.382R; peak-to-exit giveback 0.204R gross / 0.349R net.
- Win rate 1/1 (100%); PF undefined (no losing trades). Long/short split: 1 long, 0 short.

## Exit table

- trailing_stop_loss (desk BE lock only; no trail event): 1, net +1.8203 USDC, peak +0.585R, hold 21m10s.

## Plan, execution and engine agreement

- Technician SHORT confidence 0.65, zone [56.80, 57.113], stop 0.0062, target 56.25 (~2.00R from 56.9565 midpoint). Fade applied -> LONG, mirrored target 57.663.
- Backtest 233 trades, win 32.6%, PF 1.188, expectancy +0.00087, Sharpe 5.88, WF stable, MC P(profit) 0.823; primary SOL 49 trades win 34.7%. Sentiment -0.4 (negative, committee treated fade reads as anti-predictive). Committee agree 0.65. Risk approved 5x, margin 248.4137, risk 7.7008, no violations; exchange max 20x.
- Execution: live pre-execute mark 56.973, archive age 0.8 min, zone_drift 0.0, fill 57.03 inside zone (+0.1% vs live mark); side long matches faded side; margin 248.31 vs plan 248.41.
- Stop events: initial stop 56.676414; be_lock at 17:31:01 UTC at peak 0.532R -> stop 57.166872 (entry + 0.09% fees + 0.15% cushion; funding 0). No trail event: peak 0.585R < 0.7R trail arm. DB stop_loss 57.167; exit fill 57.165 is 0.002 below the rounded stop (-0.0053R, ~0.0035% price; log detected exit at current rate 57.165). This is small stop-market/dry-run slippage, not a loosened stop; net lock positive after fees.
- DB exit_reason trailing_stop_loss is Freqtrade's custom-stop label for the BE lock; dashboard maps be_lock-only exits to "BE lock (trailing_stop_loss)". Not a logic bug.

## Counterfactual

- Stored peak 0.585R < 0.7R trail arm, so trail width/ATR never engaged. Even a 0.5R trail arm would not tighten beyond the BE lock at stored peak: trail candidate 57.237 - max(0.0045*57.237, 0.1649) = 56.979 < BE lock 57.166872.
- Forward 30-minute path (through ~18:04 UTC) not available at review time: archive has no bars after 17:11 UTC. Missing data is a pending refresh tail, not a permanent gap. Cannot verify the exact trigger candle or post-exit price path yet.
- Initial stop 56.676414 (-1R) and target 57.663 (+1.79R from fill) were not reached during the held trade; no scale-out (peak 0.585R < 1R), no hard TP 7R, no stale/max-hold/signal-flip (fd=1 disables flip).

## Anomaly pass and epoch record

- Trade #86: no logic bug; followed technician/fade/backtest/sentiment/committee/risk/stop knobs. No red flags: within risk envelope, fill within zone and fresh snapshot, BE lock positive after fees, stop moved only upward, no scale-out abuse.
- Minor observation: exit fill 57.165 vs stored stop 57.167 is 2 ticks adverse (0.005R); consistent with stop-market/dry-run slippage; no archive bars yet to check the trigger candle.
- Epoch 001 v10 cumulative after #86: n=2 valid closed round trips (#85, #86), both winners; net +3.76052152 USDC; avg net R +0.240R; win rate 100%; PF n/a (zero gross loss); max drawdown 0.000R; avg peak-to-exit giveback 0.248R gross (0.391R net). Review threshold n=100 or 6 weeks; descriptive only. Decision: keep as is.
- Recommendation: no change after Trade #86 analysis.
