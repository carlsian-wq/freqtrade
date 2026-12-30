---
title: >-
  Trade review 2026-12-30: XPL short #66 +23.22 USDC (+0.710R net), trail armed
  at 0.7R
tags:
  - freqtrade
  - desk
  - trade-review
  - xpl
  - trailing-stop
  - journal-v7
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-30T16:27:31.026Z'
updatedAt: '2026-12-30T16:31:30.786Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-trades-61-64-closed-overnight-v7-1-7-93fd8bb3
    type: follows
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-30: XPL short #66 +23.22 USDC, trail armed at 0.7R and locked the win

Single closed trade #66 (XPL/USDC:USDC short), dry run, rules v7 (journal rows rules_version 7), fd=1 (faded technician long), Epoch 001 v7. Window: opened 2026-12-30 14:24:16 UTC (06:24 PST), closed 2026-12-30 16:12:07 UTC (08:12 PST); hold 107.85 min. Sources: tradesv3.dryrun.sqlite trades/orders, active user_data/desk/journal.jsonl (v7, 404 rows; cycle b18381e0312a), stop_events.jsonl, XPL 1m archive. Journal check OK. Note: the journal close row for #66 is not logged yet (trade closed mid-cycle after the 16:01 UTC cycle passed its close sync); the next hourly cycle appends it.

## Decision chain and entry

- Technician long XPL, zone [0.0258, 0.02605], stop 0.033, target 0.0276/0.0289, confidence 0.65; fade flipped to short. Backtest 44 trades, PF 2.115, expectancy +0.0165, Sharpe 5.71, MC P(profit) 0.987, WF stable. Sentiment 0.7 (bearish, favors short). Committee agree 0.78. Risk approved 4x, margin 247.85, risk 32.72 USDC (0.33% equity), exchange max leverage 5.0, violations []. One prior short open (#65 SUPER); short slots 2/2 after entry, allowed.
- Entry fill 0.025852 (requested 0.025857) inside zone [0.0258, 0.02605], pre-execute mark 0.025948, zone_drift 0.0, archive_age 7.3 min. Stop from tag sl=0.0330; 1R = 0.000853116. Initial stop 0.02670512 (entry * 1.033) matches stop_events.
- Standing note: committee size_hint suggested ~$712 margin vs risk guard's per-position cap 247.85 (10% equity/4); known mismatch, not new.

## Exit management and checks

- BE lock at 15:37:12 UTC, peak 0.511R (>=0.5), stop 0.02578996 = entry * (1 - 0.0024) exact v7 lock (0.09% fees + 0.15% cushion).
- Trail armed at 16:10:16 UTC, peak 0.71R (>=0.7), stop 0.02538093. Seven trail updates to final stop 0.02519793 at peak 0.925R; each stop strictly lower (tighter for a short), never loosened. Distance = max(0.45% of peak, 1x ATR) with ATR 0.00013493 governing (approx 0.54%). No TP (7R not hit); no scale-out (peak 0.925R < 1.0R); full size closed in one buy order 38342.
- Exit `trailing_stop_loss` at 16:12:07 UTC, fill avg 0.025224 (requested 0.02521) vs stop 0.02519793: 0.1035% through the trail stop. Stop-market overshoot of ~0.00002607/share (~1.0 USDC), yet still banked +0.736R gross. 1m bar 16:12 high 0.025237 contains the fill; stop_events agree with exit.
- Result: net +23.222133 USDC (+0.094 on margin, 9.375%), gross +0.736R, net +0.710R, peak 0.925R, MAE -0.510R. Fees stored 0.111512 open + 0.435212 close = 0.546724; funding 0.024617. Entry fill 0.37% below mark but inside the zone at the lower edge; not an anomaly.

## Counterfactual

- Post-exit 1m archive at review time has only 1 completed bar (16:13): high 0.025201, low 0.025184, close 0.025199. Relative to exit 0.025224: favorable to short +0.047R at low, no adverse excursion. The 30-minute archive-watch refresh (~16:42 UTC) has not run yet, so later bars are missing (not a permanent gap).
- Reprice at other trail/lock settings: stored peak 0.925R. If trail distance were 0.45% of peak only (0.00011278) instead of 1x ATR (0.00013493), final stop would be 0.02517578 (~0.026R tighter gross); with the same 0.1035% fill slippage gross would be ~+0.762R vs actual +0.736R. Without the trail (BE lock only, stop 0.02578996), exit would have locked only +0.073R gross before slip, roughly break-even after fees (~+0.64R less than the actual trail result). Trail added ~+0.64R net.
- No red flags: BE/trail prices match the rule, no loosening, no scale-out, no TP, fees/funding present, execute row matches DB trade, committee/risk inside envelope.

## Epoch 001 v7 running record

- Now 5 valid closed round trips (#61, #62, #63, #64, #66; #65 still open): net +25.008 USDC, PF 17.80 (gross win 26.497 / loss 1.489), win rate 80% (4/5), avg net R +0.168R, max DD 0.063R (unchanged), avg peak-to-exit giveback 0.319R. Fewer than 30 trades: descriptive only, no action; card stays open (review at n=100 or 6 weeks).

Report-only review; no config, strategy, journal, state or bot changes. Memory note is the only write.
