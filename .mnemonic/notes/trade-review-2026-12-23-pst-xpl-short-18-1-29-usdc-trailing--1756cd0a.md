---
title: >-
  Trade review 2026-12-23 PST: XPL short #18 +1.29 USDC trailing stop followed
  the v2 knobs
tags:
  - freqtrade
  - desk
  - trade-review
  - xpl
lifecycle: permanent
createdAt: '2026-12-24T05:55:14.455Z'
updatedAt: '2026-12-24T05:55:19.011Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: open-xpl-short-18-fee-be-lock-includes-the-0-05-slippage-cus-94175f14
    type: follows
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
memoryVersion: 1
---
XPL/USDC short #18 (dry run, rules v2) closed in profit on trailing_stop_loss. The exit followed the knobs. It is not the XPL #17 fee-only BE-lock bug.

Window: opened 2026-12-24 03:22:31 UTC (2026-12-23 19:22:31 PST), closed 2026-12-24 05:17:23 UTC (21:17:23 PST). Hold 1h 55m. Sources: tradesv3.dryrun.sqlite trade 18 and its two orders, user_data/desk/stop_events.jsonl, active journal cycle 18e1f2a885aa plus trade_context on cycle 309086dbc3ab. Tag desk:0e4b1187e288:sl=0.0090:fd=1. Epoch-001 stays open. One trade, so descriptive only. Do not mix with #17, which opened before the 18:58 PST v2 restart.

## Result

- Short, entry 0.024959, exit 0.024894, amount 29938, leverage 3, margin about 249.07 USDC.
- Price gross +1.946 USDC. Taker fees on both notionals about 0.672. Stored funding_fees 0.0186 was a credit in the realized number. Net realized_profit +1.293 USDC (+0.52% on stake, about +0.19R after fees). Price R at the fill is +0.29R. 1R is entry times 0.009 = 0.000224631, about 6.73 USDC gross, matching the risk_amount.
- MFE from min_rate 0.024779 is +0.801R. MAE from max_rate 0.025031 is -0.321R. The trail gave back about 0.51R of the peak, which is the 0.45% trail (0.45/0.90 = 0.50R) plus a 0.014% stop-market overshoot.

## Path

- Initial stop 0.02518363 = entry times 1.009.
- be_lock at peak 0.53R to 0.02492406 = entry times (1 - 0.0009 - 0.0005). The 0.5R cap did not bind.
- trail at peak 0.726R to 0.02490758, then at peak 0.801R to 0.02489051. Both equal min_rate plus max(0.45% of that low, 1x ATR). The 0.45% leg was wider than ATR, so ATR did not set the stop. Each stop was tighter than the previous. No scale-out (peak under 1R) and no 7R target.
- Fill 0.024894 versus last logged stop 0.02489051 and DB stop 0.02489. Overshoot about 0.014% to 0.016%. Exit reason trailing_stop_loss agrees with the trail events. is_stop_loss_trailing was already 1 at the earlier BE lock, so that flag is not evidence of a trail by itself.

## Decision match

Technician wanted a long in a trend_up regime. Fade flipped it to short (fd=1). Committee agreed at 0.62 confidence, leverage 3, stop 0.9%. Backtest in trade_context: 198 basket trades, win rate 0.308, profit factor 1.094, expectancy 0.000623, low_sample false. Sentiment score 0.4. Risk approved margin 249.12 and risk 6.73 with no violations. The fill matched that risk decision. The committee size_hint (about 2,990 notional, full 10% margin) was larger than the guard's one-slot margin (10% equity split over 4 slots). The guard won. That is the envelope, not a bug.

## Not a bug

No close journal row yet. sync_closes for cycle ac6e9a721329 ran at the 05:01 UTC cycle start; the fill was 05:17, while that cycle was still in review. The next cycle should journal it.

fee_open_cost 0.11208 is the 0.045% open fee divided by leverage 3. fee_close_cost 0.33537 is the full close-notional fee. realized_profit matches full-notional fees on both legs. Do not add those two columns together.

No knob change recommended.
