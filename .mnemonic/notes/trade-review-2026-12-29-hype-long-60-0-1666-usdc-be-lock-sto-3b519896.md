---
title: >-
  Trade review 2026-12-29 HYPE long #60: -0.1666 USDC BE lock stop-out, knobs
  followed
tags:
  - freqtrade
  - desk
  - trade-review
  - hype
  - be-lock
  - trailing-stop
  - label-bug
  - rules-v6
lifecycle: permanent
createdAt: '2026-12-30T04:05:56.474Z'
updatedAt: '2026-12-30T16:31:31.872Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-29-dym-long-59-0-1869-usdc-desk-stale-k-2f7258d6
    type: related-to
  - id: trade-review-2026-12-28-ena-long-56-0-505-usdc-on-fee-be-loc-b8009842
    type: related-to
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
memoryVersion: 1
---
Trade #60 HYPE/USDC:USDC long closed 2026-12-30 03:53:57 UTC (2026-12-29 19:53 PST). Dry run, rules v6, entry cycle 2403ff7e31c9 (fd=1). Net -0.16661331 USDC (-0.0224R net, +0.0661R gross, -0.0673% margin, -0.0224% notional, -0.0017% day-start equity 9900.07093407). Exit_reason trailing_stop_loss came from the fee-BE lock; knobs followed, no logic bug. The loss is stop-market slippage through the BE lock exceeding its 0.05% cushion.

Opened 2026-12-30 01:27:49.902525 UTC (2026-12-29 17:27:50 PST), held 146.128 min. Cycle 2403ff7e31c9: refresh 01:23:22 UTC; technician 01:24:39 UTC wrote HYPE short in trend_down, zone [64.917, 65.12], stop_distance 0.01, targets [63.484, 62.50], confidence 0.72; fade flipped to long (fd=1), target [66.553]. Backtest 01:25:43 UTC: HYPE long 15m, 188 trades, WR 35.64%, PF 1.258, Sharpe 6.47, expectancy +0.0018, max DD 0.41%, primary_share 0.2766, MC P(profit) 88.1%, walk-forward stable; committee noted primary HYPE block weak (expectancy -0.0009, WR 32.7%). Sentiment +0.4. Committee 01:27:49 UTC agree confidence 0.62, leverage 3.0, stop 0.01, size_hint again described the 10% aggregate margin cap as single-trade ($990 margin / $2,970 notional) vs guard 2.5% per-slot margin; standing wording mismatch, no order impact. Risk approved margin 247.50177335, risk_amount 7.4250532, equity 9900.07093407, 0 positions open, requested leverage 3.0 <= exchange max 10.0, daily_locked false. v6 live pre-execute guard (trade_context): mark 64.917, archive_age_min 5.8 (<=10), entry_zone [64.917, 65.12], zone_drift 0.0 (<=0.5%), first target 66.553 was 2.52R from mark and 2.37R from fill (>=1R). Execute 01:27:49 UTC filled 11.42 HYPE at 65.014 (requested 65.014, inside zone), order 132, stake 247.48662667, notional 742.45988, 3x. Entry tag desk:2403ff7e31c9:sl=0.0100:fd=1. 1R = 0.65014 price = 7.4245988 USDC. Initial stop event 64.36386 (DB stop_loss 64.364); DB initial_stop_loss 62.847 is the leverage-scaled guard (-3.33% price = 10% margin at 3x), tag stop authoritative.

Stored max_rate 65.372 = +0.5507R peak; stored min_rate 64.708 = -0.4707R MAE (1m archive lows at 02:13-02:14 UTC). stop_events has only initial and be_lock: be_lock at 03:37:31 UTC at current 65.351, peak_r 0.518 >= 0.5R, mae_r -0.471, atr 0.1760714; prev_stop 64.36386 -> stop 65.1050196 (= open_rate * (1 + 0.0009 + 0.0005), fee BE + 0.05% buffer). Stored peak 0.5507R never reached 0.7R trail arm (65.469), so no trail event and trail never armed; stop only tightened, never loosened. Exit at 03:53:57.596 UTC: order 133 sell market, requested 65.071, filled 65.057, tag trailing_stop_loss; fill was 0.0738% below the 65.10502 stop (0.5484 USDC below exact stop fill). BE-lock precondition (peak >= 0.5R) met; exit valid. Freqtrade labels any custom stop change trailing_stop_loss and sets is_stop_loss_trailing=1 even though only be_lock fired; standing label quirk (XPL #17, ENA #56), dashboard reads stop_events so no false trail display. Close row logged 04:02:46 UTC under next cycle 140dd4cb2cb2 (rv6), next-cycle logging; no open trades at review. No scale-out, one entry and one exit fill. Peak-to-exit giveback 0.4845R (3.5973 USDC).

Gross +0.49106; actual fees 0.668434869 (open 0.334106946 + close 0.334327923, 0.045% notional each leg); DB fee_open_cost 0.111368982 is the standing margin-based field; funding +0.010761564 credit; net -0.16661331 reconciles. Negative despite the fee-BE lock because exit slippage (0.0738%, 0.5484 USDC) exceeded the 0.05% cushion; at exact stop 65.10502 net would be +0.3818 (+0.0514R). Same pattern as STRK #43 gapping through the 0.05% cushion.

Counterfactual: stored peak 0.5507R is below the 0.7R trail arm, so current trail settings (0.45% or 1*ATR) would not have armed; only the BE lock applied. Repricing the stored peak: exact stop fill +0.3818 (+0.0514R); 0.10% BE buffer (65.13753) +0.753 (+0.1014R); 0.15% buffer (65.17003) +1.124 (+0.1514R); 0.45% trail from peak (65.07783) +0.0712 (+0.0096R); 1*ATR trail from peak (65.19593) +1.420 (+0.1912R). These are hypothetical, not applied; any knob change resets epoch count per the epoch card. Forward path: exit 03:53:57.596 UTC, 30m horizon to 04:23:57 UTC. HYPE 1m archive latest bar is 04:00 UTC (7 post-exit bars 03:54-04:00; 23 minutes 04:01-04:23 missing). archive_watch has horizon job for trade 60 due 04:25:12 UTC with attempts 0, not yet run; the missing tail is not a permanent gap. Available post-exit bars: high 65.100 at 03:54, low 64.999 at 03:56, last close 65.000 at 04:00; no initial stop or target touched; holding to 04:00 close would be -0.651 USDC gross vs exit.

Scorecard rules v6 active window (#59-#60): n=2, long 2/short 0, net +0.0203 USDC, gross +1.0903, fees 1.1142, funding +0.0441 credit, PF 1.122, win rate 50%, avg net R -0.0013R. Exit table: desk_stale 1 net +0.1869 avg peak 0.191R hold 90.1m; trailing_stop_loss (BE lock only) 1 net -0.1666 avg peak 0.551R hold 146.1m. Rules v5 closed window #51-#58 unchanged: 8 trades, net -17.2257, PF 0.658, win rate 50%, avg net R -0.0730R; not mixed. Epoch 001 card is still OPEN (only card in epochs/): cumulative valid closed since 2026-12-19 n=59, net -99.73 USDC, PF 0.736, win rate 52.5%, avg net R +0.109R; n=59 <100 and under 6 weeks from 2026-12-19, so no epoch decision yet and no mid-epoch re-tuning. Descriptive only (v6 n=2 <<30, v5 n=8).

Anomaly pass: no logic bug in trade #60; guard, risk, fill, BE-lock precondition and stop execution are consistent. It is a strategy that lost money while following its knobs, with exit slippage over the 0.05% BE cushion. Recommendation (do not apply): operator may consider widening be_slippage_buffer from 0.05% toward 0.10-0.15% to cover observed stop-market overshoot (compare STRK #43, ENA #56, HYPE #60 0.074%); any knob change resets the epoch count and starts a new card, so wait for a separate operator request. Optional label note: exit_reason trailing_stop_loss remains Freqtrade's generic custom-stop label; stop_events shows only be_lock. Standing benign notes: committee size_hint wording mismatch; DB fee_open_cost margin-based; stored max_rate 65.372 vs 1m archive high 65.387 (stored reading used, no exit impact). Memory write is the only write; no config, strategy, journal, state or changelog edits.
