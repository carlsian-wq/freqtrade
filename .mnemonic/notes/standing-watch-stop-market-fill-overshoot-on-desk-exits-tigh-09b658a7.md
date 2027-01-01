---
title: 'Standing watch: stop-market fill overshoot on desk exits (tighten if frequent)'
tags:
  - freqtrade
  - desk
  - standing-watch
  - stop-market
  - slippage
  - trailing-stop
  - be-lock
lifecycle: permanent
createdAt: '2026-12-30T16:31:30.207Z'
updatedAt: '2027-01-01T19:32:28.024Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-xpl-short-66-23-22-usdc-0-710r-net-t-aabd3485
    type: related-to
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: related-to
  - id: trade-review-2026-12-30-zec-short-67-29-23-usdc-desk-max-los-5f92b025
    type: related-to
  - id: standing-watch-desk-max-loss-exit-priority-and-committee-evi-6e96cb88
    type: related-to
  - id: trades-80-81-pump-short-review-trailing-stop-loss-stop-loss--337e4f0e
    type: related-to
  - id: trade-82-near-short-review-trailing-stop-loss-11-33-usdc-v9--a92f33d6
    type: related-to
  - id: trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502
    type: related-to
memoryVersion: 1
---
# Standing watch: stop-market fill overshoot on desk exits

Operator instruction (2026-12-30): watch stop-market fill overshoot on future closed desk trades. If it becomes a frequent occurrence, we may want to tighten it up. Report-only for now - no config, strategy, journal or bot change authorized.

## What to track per review

- For every stop/trail exit, record stop price vs actual fill: overshoot % of stop, USDC cost, and R cost.
- Note whether the exit was a BE lock (v7 lock uses 0.09% fee + 0.15% cushion) or a trail (ATR-based distance, no cushion).
- Flag frequency: e.g. how many of the last N stop exits overshot, average/max overshoot %, and whether outliers cluster on the same coin or market conditions.

## Baseline seen so far

- #60 HYPE long (v6 BE lock, 0.05% cushion): stop 65.10502 -> fill 65.057, 0.0738% through the lock, net -0.1666 USDC; led to v7 cushion 0.15%.
- #62 DOT short (v7 BE lock): stop 0.54041987 -> fill 0.54067, 0.046% through; net +0.7668 USDC.
- #64 NEAR short (v7 BE lock): stop 2.45659 -> fill 2.4574, 0.033% through; net +1.4656 USDC.
- #66 XPL short (trail, ATR distance): stop 0.02519793 -> fill 0.025224, 0.1035% through (~1.0 USDC, ~0.031R); still net +23.2221 USDC. This is the watch trigger.

No change applied. Revisit only if operator requests after the pattern shows frequency.
