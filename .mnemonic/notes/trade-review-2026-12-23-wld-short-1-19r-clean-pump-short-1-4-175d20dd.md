---
title: >-
  Trade review 2026-12-23: WLD short +1.19R clean, PUMP short -1.41R on a 1.06%
  stop overshoot
tags:
  - freqtrade
  - desk
  - trade-review
  - stop-loss
  - slippage
  - epoch
lifecycle: permanent
createdAt: '2026-12-23T20:11:00.212Z'
updatedAt: '2026-12-24T03:09:49.988Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
  - id: trade-review-2026-12-23-pst-wld-short-16-0-577r-trail-armed--8cfcb209
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-23 (trades 14 and 15, both faded fd=1)

## WLD short #14 - clean winner, +1.19R realized (+24.05 USDC)

- 3x, sl=0.027, entry 0.26479, half scale-out at 0.2573 = 1.05R, remainder trailed to exit 1.40R at 0.25479.
- Stop path fully compliant: BE lock at peak 0.536R, first trail at 0.832R, 25 monotonic tightenings to peak 1.70R, never loosened. MAE -0.10R.
- Use this as the reference for a well-managed trade.

## PUMP short #15 - heavy loss, -1.41R realized (-49.52 USDC)

- 5x, sl=0.028, entry 0.002662, stop 0.002736, **fill 0.002765 (1.06% beyond the stop)** on a fast 5m spike. Planned risk was 35 USDC (-1.0R); the overshoot cost about 14 USDC extra.
- The dry-run engine fills at the current rate when it detects the crossing, not at the stop price - same class as FIL's 0.21% overshoot, five times bigger at 5x.
- Entry stop was 2.0% (bot default) and the desk tag stop widened it to 2.8% at entry; the tag is authoritative by design, but the effective risk was the larger number.
- Committee had agreed on 63 trades, PF 1.46, MC 90.5% positive, WF stable - a reasonable bet that lost.
- Recommendation (NOT applied): consider capping leverage around 3x when the stop is >= 2.5%, so spike slippage costs less.

## Counterfactual

Not possible for either exit: the 1m archive last bars were 19:02-19:03 UTC, before the exits (the archive refreshes at cycle start only). Missing data reported, not reconstructed.

## Epoch snapshot (epoch-001)

- n=14, PF 1.15, win rate 50%, expectancy +0.06R, cumulative +0.89R.
- Faded trades (11): mean +0.30R. Anti-fade (3): mean -0.79R.
- Realized R = profit / initial risk (max_stake_amount x leverage x sl from the tag), which is the correct measure for scaled trades.
