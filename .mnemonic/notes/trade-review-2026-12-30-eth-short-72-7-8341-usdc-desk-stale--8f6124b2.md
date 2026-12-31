---
title: >-
  Trade review 2026-12-30 ETH short #72: -7.8341 USDC desk_stale, v8-origin,
  knobs followed (entry stale-snapshot caveat)
tags:
  - freqtrade
  - desk
  - trade-review
  - eth
  - desk-stale
  - rules-v8
lifecycle: permanent
createdAt: '2026-12-31T02:44:20.455Z'
updatedAt: '2026-12-31T13:55:23.687Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
  - id: trade-review-2026-12-31-overnight-72-76-43-59-usdc-v8-origin-b6fe7714
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-30 ETH short #72: -7.8341 USDC desk_stale, v8-origin, knobs followed

**Window:** 2026-12-30 16:58 PST open / 18:28 PST close (2026-12-31 00:58:47 to 02:28:52 UTC). Dry run. Report only, no config/strategy/journal/state edits.

## Trade #72 facts

- Pair ETH/USDC:USDC short, cycle `d75e3c37c4d5`, tag `desk:d75e3c37c4d5:sl=0.0185:fd=1` (technician said long, fade flipped to short).
- Entry 1636.3 (requested 1636.6), amount 0.7507 ETH, notional ~1228.37, 5x leverage, margin 245.674 USDC, equity 9828.995, risk_amount 22.73 USDC.
- Technician/committee ran on `google/gemini-3.5-flash-lite#high` during the temporary NIM nemotron outage (restored 02:10 UTC); backtester/sentiment on NVIDIA models.
- Backtest 50 trades, PF 1.282, expectancy 0.00310, Sharpe 2.141, WF stable, MC P(profit) 74.65%, primary share 0.24; sentiment -0.4; committee agree 0.85.
- Exit `desk_stale` at 1645.3 (requested 1645.2), held 90.08 min, fill 02:28:52 UTC inside 02:28 1m bar (1645.1-1646.1).
- Gross -6.7563, fees 1.1086, funding +0.0308 (positive funding_fees = short received rebate), net -7.83411753 USDC = -0.3447R (1R = 22.7249 USDC at open_rate * 0.0185).
- Peak 0.099R (DB min_rate 1633.3; 1m archive low 1632.6 at 01:44 implies ~0.122R), MAE 0.733R (DB max_rate 1658.5; archive high 1659.0). Both below BE lock 0.5R, trail 0.7R, stale peak cap 0.25R.
- `stop_events.jsonl` only has initial event (stop 1666.57155, funding_fees 0.0); stop never moved.

## Anomaly pass

- **Entry stale snapshot (v8-era, same family as UNI #68):** v8 `trade_context` mark 1629.9 (00:55 1m close) with archive_age 3.8m under old 10m limit; fill 1636.3 was 0.39% above mark and outside the faded [1620,1630] zone top by 6.3. Under v9 (effective 01:53 UTC rotation) the 3.8m age exceeds the 2m limit and triggers the one-coin refresh guard. Trade opened 00:58 UTC, before v9 rotation; excluded from v9 sample and not a current-code bug. For a short the higher fill is not adverse price slippage per se, but the stale snapshot/zone miss is confirmed pre-v9 exposure.
- **desk_stale exit:** preconditions met (held 90.08 >= 90, peak 0.099R < 0.25R); close fill matches 1m bar; follows knobs. Not a bug.
- **Journal close row:** absent at 02:44 UTC because no cycle ran after the 02:28 close; next `sync_closes` should journal it (expected). **Archive watch:** post-close refresh ran 02:31 UTC adding bars through 02:30; horizon job due 03:00:07 UTC, so forward counterfactual incomplete (only 02:29-02:30 bars: o1645.7 h1646.0 l1645.4 c1645.9; o1646.0 h1647.9 l1645.1 c1645.1).

## Scorecard buckets

- V8-origin closed bucket now n=4 (#69 ENA, #70 AAVE, #71 UNI, #72 ETH): net -73.728 USDC, gross -69.733, fees 4.0257, funding +0.0308, win rate 0/4 (0%), PF 0.00, avg net R -0.882R, max DD 3.529R. Exit table: stop_loss 3 trades net -65.894; desk_stale 1 trade net -7.834.
- Archived Epoch 001 v8 card written at rotation: n=3 closed (#69-#71), net -65.89, PF 0.000, win 0/3, avg -1.061R, max DD 3.184R.
- Active Epoch 001 v9: n=0 closed as of 2026-12-31 02:44 UTC; #72 is v8-origin excluded from v9 count; #73 ENA short still open (v8-origin). Descriptive only (<30).
