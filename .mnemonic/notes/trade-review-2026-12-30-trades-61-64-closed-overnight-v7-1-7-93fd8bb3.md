---
title: >-
  Trade review 2026-12-30: trades #61-64 closed overnight, v7 +1.79 USDC, BE
  cushion works
tags:
  - freqtrade
  - desk
  - trade-review
  - journal-v7
  - epoch-001
  - be-lock
lifecycle: permanent
createdAt: '2026-12-30T14:20:51.014Z'
updatedAt: '2026-12-30T14:20:52.759Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: follows
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-30: trades #61-64 closed overnight (first v7 / Epoch 001 v7 sample)

Window: trades #61-#64, closed 2026-12-30 09:48:57 UTC (#61) to 14:00:27 UTC (#64), all opened 08:18-13:17 UTC (Pacific 01:48-06:00 PST). All four are v7 rules (journal rows rules_version 7), faded technician (fd=1), shorts, and the first 4 closed round trips in Epoch 001 v7. Sources: `tradesv3.dryrun.sqlite` trades/orders, active `user_data/desk/journal.jsonl` (v7, 325 rows), `user_data/desk/stop_events.jsonl`, and 1m archives for NEAR/DOT/XPL.

## Headline

- 4 closed round trips, net +1.785967 USDC, PF 2.20 (gross win 3.2750 / gross loss 1.4890), win rate 75% (3/4), avg net R +0.0327R (sum +0.1307R). All four short; no longs.
- Exits: `desk_stale` 2 trades (#61, #63), net +1.042610 / -1.489023 USDC (total -0.446413), avg peak 0.209R, avg hold 90.06 min. `trailing_stop_loss` hard label 2 trades (#62, #64), both actually BE-lock exits, net +0.766755 / +1.465625 USDC (total +2.232380), avg peak 0.547R, avg hold 62.7 min.
- No logic bugs found. All four followed the knobs. v7 BE-lock cushion 0.15% confirmed live: #62 lock 0.54041987 = 0.54172*(1-0.0024); #64 lock 2.45659 = 2.4625*(1-0.0024), both filled 0.046% / 0.033% through the lock and still closed net positive (cushion absorbed the overshoot).

## Per trade

- #61 NEAR short 2.3812 -> 2.3771, exit desk_stale at 09:48:57 UTC, hold 90.09 min, peak 0.2004R (<0.25), net +1.042610 USDC (+0.0383R). Entry fill 2.3812 was 0.51% above the zone [2.352,2.3691] (pre-execute mark 2.3623 in zone; 1s fill spike). For a short that was favorable slippage. No stop events after initial. Valid stale exit.
- #62 DOT short 0.54172 -> 0.54067, BE lock fired (labeled trailing_stop_loss) at 12:39:12 UTC, hold 82.37 min, peak 0.5399R (>=0.5, <0.7 no trail), net +0.766755 USDC (+0.0861R). stop_events be_lock 0.54041987, exit fill 0.046% through lock. Entry fill 0.54172 was 0.22% below zone low 0.5429 (zone_drift 0.002376, within 0.5% guard, mark 0.54161). Valid.
- #63 XPL short 0.025317 -> 0.025325, exit desk_stale at 12:53:12 UTC, hold 90.02 min, peak 0.2183R (<0.25), net -1.489023 USDC (-0.0633R). Price move only -0.017R gross; fees/funding made it a loss. 5x = exchange max 5x, allowed. Valid stale exit.
- #64 NEAR short 2.4625 -> 2.4574, BE lock fired (labeled trailing_stop_loss) at 14:00:27 UTC, hold 43.06 min, peak 0.5542R (>=0.5, <0.7 no trail), net +1.465625 USDC (+0.0697R). stop_events be_lock 2.45659, exit fill 0.033% through lock. Valid.

## Counterfactuals

- Stale exits forward 1m paths: #61 NEAR after exit 2.3771, next 60m low 2.360 (+0.326R further favorable) and high 2.3892 (+0.231R adverse); next 120m high 2.4633 (+1.645R adverse). #63 XPL after exit 0.025325, next 60m low 0.025277 (+0.100R further favorable) and high 0.025636 (+0.647R adverse); archive tail high 0.026072 (+1.553R adverse). Both stale exits avoided larger reversals; all 60m bars present (XPL only 84 bars to archive tail 14:17, 120m window incomplete by 36 bars).
- BE-lock repricing: stored peaks 0.5399R / 0.5542R never reach the 0.7R trail trigger. At the old v6 0.05% cushion, locks would sit at 0.54096 / 2.45905 vs v7 0.54042 / 2.45659; v7 widened locked profit by ~0.083R / ~0.059R gross. Without BE lock, #64 later ran to 2.4813 high (adverse ~-0.45R vs entry) and was 2.4668 at archive tail; BE lock banked +0.12R gross. #62 later traded down to 0.53823 at 13:44 (hindsight +0.537R gross if held), but the lock triggered first.

## Anomaly pass

- No logic bugs. `trailing_stop_loss` on #62/#64 is Freqtrade's generic custom-stop label; stop_events show be_lock only, no trail event, and is_stop_loss_trailing=1. Known label, not a bug.
- Stale preconditions met for both #61 (90.09 min, peak 0.200R) and #63 (90.02 min, peak 0.218R). No stop loosened, no scale-out, fees/funding present, execute rows match DB trades, all committee/risk decisions inside envelope (leverage <=5, margin 247.5 = 10%/4 per-position cap, <=2 per side).
- Standing note: committee size_hint still suggests larger margin than the risk guard's per-position cap (e.g. #61 hint ~990 USDC vs executed 247.5 USDC); already known, not new.

## Epoch 001 v7 record

- Window 2026-12-29 PST open to 2026-12-30 06:00 PST; n=4 valid closed round trips (all fd=1), net +1.786 USDC, PF 2.20, win rate 75%, avg net R +0.0327R, max DD 0.0633R (close order #61,#62,#63,#64), avg peak-to-exit giveback 0.346R (net exit R). Fewer than 30 trades: descriptive only, no action; card stays open (review at n=100 or 6 weeks).
- Trade #65 (SUPER short) was still open at review time; excluded.

Report-only review; no config, strategy, journal, state or bot changes. Memory note is the only write.
