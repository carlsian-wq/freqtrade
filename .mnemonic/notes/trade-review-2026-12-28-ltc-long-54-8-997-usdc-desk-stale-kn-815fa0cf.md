---
title: 'Trade review 2026-12-28 LTC long #54: -8.997 USDC desk_stale, knobs followed'
tags:
  - freqtrade
  - desk
  - trade-review
  - ltc
  - desk-stale
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-28T20:41:49.422Z'
updatedAt: '2026-12-29T13:45:53.198Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-27-strk-long-53-11-24-usdc-trail-exit-k-53a1ebb2
    type: related-to
  - id: trade-review-2026-12-28-ltc-long-57-5-715-usdc-trail-exit-kn-d2a956f8
    type: related-to
  - id: trade-review-2026-12-29-dym-long-59-0-1869-usdc-desk-stale-k-2f7258d6
    type: related-to
memoryVersion: 1
---
Trade #54 LTC/USDC:USDC long closed desk_stale at 2026-12-28 18:43:27 UTC (10:43 PST). Dry run, rules v5, cycle 5f0187aa174c, parent 79f155620c10. Net -8.997 USDC. Knobs followed. Not a logic bug. No change recommended. One trade, descriptive only.

Opened 17:13:23 UTC (09:13 PST), held 90.07 minutes. Tag desk:5f0187aa174c:sl=0.0130:fd=1. Technician short was faded to long. Fill 39.798 inside zone \[39.65, 39.80]. Mark at decision 39.713, archive age 9.4 min, zone drift 0. Margin 247.62 USDC at 5x matched the risk decision (per-slot cap of the 10% book / 4). Exchange max leverage 10. One stop event, initial desk stop 39.281, never moved. The DB initial_stop_loss 39.003 is the futures guard, not the desk stop.

1R = 0.517 (open 39.798 times 1.3%). Stored peak max_rate 39.872 is +0.143R, under the 0.25R stale gate and under the 0.5R breakeven lock. Stored MAE min_rate 39.495 is -0.59R. Exit 39.545 is -0.49R before fees. Stale requires held >= 90 min and peak < 0.25R. Both were true. No scale-out, no trail, signal flip blocked because fd=1.

Backtest passed the v5 gate: 136 trades, PF 1.19, Sharpe 3.66, MC P(profit) 77%, walk-forward mixed. Primary LTC expectancy positive (33 trades). Sentiment -0.4. Committee agreed at 0.6 and said the score was mildly negative, not a veto. One sentiment risk line treats a rebound above 40.214 as bad for the long; that is the short invalidation pasted onto the fade. It did not change the order.

Forward path, 1m archive, 30 minutes after the 18:43 exit minute, complete (archive last bar 20:01 UTC). High 39.666 at 18:49, still under the 0.25R price 39.927. Low 39.12 at 19:12, through the resting stop 39.281. The stale exit at -0.49R beat holding into that stop. The next LTC long the same hour (cycle 0d993f1ce0b6, 19:12 UTC) was skipped mark_outside_entry_zone (mark 39.175, 0.95% below \[39.55, 39.80]) before execute, so the 60-minute loss cooldown was not the row that fired.

## After the stale exit

Long direction is up. From the 39.545 exit, the 1m archive through 20:01 UTC (78 bars, last stored bar) made a high of 39.666 at 18:49 UTC, +0.121 and still below the 39.798 entry. It never reclaimed the entry, the 0.25R price 39.927, or the 40.45 target. The low was 39.12 at 19:12 UTC, through the 39.281 stop. Last close 39.241, about 0.30 under the exit. The bounce was in the trade's direction for roughly 20 minutes; the rest of the available tape was against the long.
