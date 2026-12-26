---
title: 'Open XPL short #18 fee BE lock includes the 0.05% slippage cushion'
tags:
  - freqtrade
  - desk
  - trade-review
  - xpl
lifecycle: permanent
createdAt: '2026-12-24T04:35:49.835Z'
updatedAt: '2026-12-26T17:06:45.694Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
  - id: trade-review-2026-12-26-09-03-pst-strk-long-43-be-lock-gappe-36fc97d4
    type: related-to
memoryVersion: 1
---
Open XPL short #18 (dry run) is running the fixed 0.5R breakeven lock. The stored stop matches entry times (1 - 0.14%), fees plus the 0.05% slippage cushion. XPL #17 was the pre-fix fee-only lock.

Checked 2026-12-23 about 20:34 PST. Sources: tradesv3.dryrun.sqlite trade 18 and user_data/desk/stop_events.jsonl. The bot process that owns the trade started 2026-12-23 18:58:57 PST, and the trade opened 19:22:31 PST (2026-12-24 03:22:31 UTC), so it is after the BE-lock restart.

## Stored readings

- Pair XPL/USDC:USDC, short, open, tag desk:0e4b1187e288:sl=0.0090:fd=1, leverage 3, amount 29938, stake about 249.07 USDC.
- Open rate 0.024959. Initial desk stop in the event log 0.02518363, which is entry times 1.009. The DB initial_stop_loss 0.02579 is the leverage-scaled guard, not the desk stop.
- be_lock event 2026-12-24 04:33:26 UTC, peak_r 0.53, mae_r -0.321, stop 0.02492406. No trail event.
- DB stop_loss is 0.024924, the same price rounded to 6 decimals. is_stop_loss_trailing is 1 only because freqtrade sets that flag on any custom stop change. Peak from min_rate 0.024825 is about 0.60R, still under the 0.7R trail arm, so Trail armed should stay off and fee_be_lock should stay on.

## Formula check

Exact lock is 0.024959 times (1 - 0.0009 - 0.0005) = 0.0249240574. round(..., 8) is 0.02492406, matching the event. The 0.5R cap (0.00449) does not bind; the lock used is 0.0014. The pre-fix fee-only price would have been 0.02493654.

A fill at the 6-decimal stop is about +0.38 USDC after the 0.045% taker fees. The 0.038% overshoot that lost money on #17 would still be about +0.09 USDC here. The same overshoot on the old fee-only stop would be about -0.30 USDC. That is arithmetic on the stored prices, not a fill.
