---
title: 'Trade review 2026-12-27 STRK long #53: +11.24 USDC trail exit, knobs followed'
tags:
  - freqtrade
  - desk
  - trade-review
  - strk
  - trailing-stop
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-28T05:10:16.363Z'
updatedAt: '2026-12-28T20:41:50.003Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-27-strk-long-51-and-super-long-52-23-97-f3d90634
    type: related-to
  - id: trade-review-2026-12-28-ltc-long-54-8-997-usdc-desk-stale-kn-815fa0cf
    type: related-to
memoryVersion: 1
---
Report-only review of dry-run trade 53, rules v5. Window 2026-12-28 04:12:47Z to 04:39:57Z (20:12-20:39 PST). STRK/USDC long, faded (fd=1), tag desk:333ff7c7ddda:sl=0.0170:fd=1. Net +11.2388 USDC, exit trailing_stop_loss, hold 27.2 min. No logic bug.

## Plan

Technician short, faded to long. Zone [0.0574, 0.0577], mark 0.05724, archive age 7.8 min, zone_drift 0.002787 (0.28% below the zone, inside the 0.50% guard). Fill 0.05706 is 0.59% below the zone low, a market-buy slip past the band the mark had already cleared. Not a stale snapshot and not the KAITO #50 pattern. 5x equals the STRK exchange max. Margin 247.33 USDC is the 10%/4 per-position cap; risk at stop 21.02 USDC. Basket backtest 85 trades, PF 1.36, Sharpe 4.14, walk-forward stable (window 3 negative), MC P(profit) 85.5%. Primary STRK block was weak (17 trades, negative expectancy, 20% share); not a red flag. Funding note on the backtest was "constant fallback". Sentiment +0.7 on Starknet headlines. Committee agreed at 0.65. One entry and one exit. Funding 0 is correct (no funding hour crossed). Round-trip fees about 1.12 USDC; price gross about +12.36.

## Exit

1R = 0.05706 * 0.017 = 0.000970. Peak +0.907R (max_rate 0.05794), exit +0.588R at 0.05763, MAE -0.082R. Dollar result +0.53R. Stop events: initial 0.05608998, BE lock 0.05713988 at peak 0.526R (fee 0.09% plus 0.05% cushion), then three trail ratchets 0.05745, 0.05753, 0.05763. Each trail stop is the peak minus the 1m ATR (0.00031), which was wider than 0.45% of price. Stops only tightened. Fill equals the last trail and the bot exit rate. The 1m trade-candle lows after 04:34Z did not print 0.05763; the book bid did. Not a same-tick ratchet fill (stop set 04:34:46Z, exit 04:39:57Z).

## Forward

Archive through 05:01Z, about 22 minutes after the exit, not a full 30. High 0.05783, low 0.05715 (back at the BE lock), last 0.05719. Target 0.05875 was not reached. The trail exit beat holding through the available path. Bars after 05:01Z were not stored yet.

Epoch: rules v5, this close only, descriptive. No change.
