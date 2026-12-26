---
title: >-
  Trade review 2026-12-24: XPL short #17 -0.05R on fee-BE lock; trail never
  tightened, label bug
tags:
  - freqtrade
  - desk
  - trade-review
  - stop-loss
  - be-lock
  - trailing-stop
  - dashboard
  - epoch
lifecycle: permanent
createdAt: '2026-12-24T01:55:08.545Z'
updatedAt: '2026-12-26T17:06:45.700Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-23-wld-short-1-19r-clean-pump-short-1-4-175d20dd
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
  - id: trade-review-2026-12-23-pst-wld-short-16-0-577r-trail-armed--8cfcb209
    type: related-to
  - id: open-xpl-short-18-fee-be-lock-includes-the-0-05-slippage-cus-94175f14
    type: related-to
  - id: trade-review-2026-12-23-pst-xpl-short-18-1-29-usdc-trailing--1756cd0a
    type: related-to
  - id: trade-review-2026-12-25-21-15-pst-dym-short-38-closed-on-the-794de88e
    type: related-to
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-24 - XPL short #17 (report only)

Window: opened 2026-12-24 00:25:42 UTC, closed 01:37:27 UTC (1h11m45s). XPL/USDC:USDC short, 5x, faded fd=1, cycle 60cbec708db6, sl=0.0073. Sources: tradesv3.dryrun.sqlite, journal.jsonl, stop_events.jsonl, desk_state.json, 1m archive.

## Result

- Entry 0.024986, exit 0.024973 (requested 0.024966). Realized -0.4565 USDC = -0.050R (1R = 9.08 USDC), -0.18% margin.
- Gross price PnL +0.6472; fees -1.1193 (0.09% round trip); funding +0.0155 credit.
- Peak 0.724R (min_rate 0.024854), MAE -0.08R (max_rate 0.025).
- Decision: technician long 0.65 -> fade applied short; committee agree 0.60 on 184 backtest trades PF 1.08 expectancy +0.0004; sentiment 0.4; risk approved 9.08 USDC risk / 248.8 margin. Executed short matched plan; envelope OK.

## What actually fired (key finding)

- stop_events: initial stop 0.0251684 (tag 0.73%), then be_lock at 00:45:21 peak 0.537R -> stop 0.02496351 = entry*(1-0.0009), exact round-trip fee breakeven. No trail event ever written.
- Peak 0.724R crossed the 0.7R trail gate but 0.45% trail candidate = 0.0249658 was LOOSER than the BE lock 0.0249635, so min() kept the tighter BE stop (never loosened, no trail event). With sl=0.73% the 0.45% trail only beats the fee-BE lock above peak ~0.7364R - missed by 0.012R (~2.3 price ticks).
- Stop triggered at mark 0.024966 (stop 0.0249635), fill 0.024973 = 0.038% / 0.052R / 0.47 USDC past stop. At the exact stop price net would be +0.0158 USDC (+0.002R); slippage made it -0.4565 USDC.
- exit_reason 'trailing_stop_loss' and is_stop_loss_trailing=1 are freqtrade flags set by ANY custom stop change (including the BE lock). It was NOT a trail-armed exit.
- Same class: #5 TRUMP short -0.13R (be_lock only), #12 BTC short -0.01R (be_lock only). Every exit that followed a stored trail event (7 trades: #2,#3,#9,#10,#11,#13,#14) was positive.

## Recommended fixes (NOT applied - report only)

1. dashboards/reporting bug: dashboard.py _open_frame sets trail = state['trail'] or bool(trade.get('is_stop_loss_trailing')); that OR fallback marks 'Trail armed' ON for be_lock-only trades. Recommend relying on stored 'trail' event only (or stop treating freqtrade is_stop_loss_trailing as desk trail armed).
2. BE lock has zero slippage cushion at exact fee parity. Recommend adding a small buffer (e.g. round_trip_fee + ~0.05% price or 1-2 ticks) so normal dry-run stop-fill slippage still nets >= 0; with a 0.05% buffer #17 would stay ~+0.02R at the same fill.
3. Optional: tight stops (0.73%) need peak > ~0.736R for the 0.45% trail to beat the BE lock - not a bug, just awareness; peak hit 0.724R.

## Counterfactual (stored peak 0.724R, zero-slip net R)

- trail_pct 0.45%: no tightening, actual -0.050R.
- 0.40%: locks +0.18R gross / +0.06R net; 0.35%: +0.25R / +0.13R net; 0.30%: +0.32R / +0.19R net.
- XPL 1m archive ends 00:56 UTC (41m before exit) and has no post-exit bars; missing data reported, no reconstruction.

## Epoch record (descriptive only, n=15 < 30)

Closed desk trades #2-#17 (#1 4-min force_exit probe excluded as prior epochs; #16 WLD open): net -46.28 USDC, win rate 46.7% (7/15), USDC PF 0.66 (wins 91.46 / losses 137.74), R sum +0.83R (mean +0.055R), R-basis PF 1.14. Fees 12.11, funding -0.47.
Exit reasons: trailing_stop_loss n=10 net +89.27 avg peak +1.19R hold 198m (of which 3 be_lock-only losers: #5,#12,#17 net -2.20; 7 trail-armed all positive +91.47); stop_loss n=5 net -135.55 avg peak +0.21R hold 367m.
Fade split: fd=1 n=10 net -30.56 mean +0.12R (sum +1.23R); fd=0 n=1 net -19.23 -1.06R; pre-fd n=4 net +3.51 mean +0.165R. Short n=12 net -6.68 avg +0.15R; long n=3 net -39.59 avg -0.33R.
