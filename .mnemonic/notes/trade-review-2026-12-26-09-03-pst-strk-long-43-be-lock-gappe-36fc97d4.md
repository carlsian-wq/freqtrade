---
title: >-
  Trade review 2026-12-26 09:03 PST: STRK long 43 BE lock gapped through the
  0.05% cushion and closed negative
tags:
  - freqtrade
  - desk
  - trade-review
  - strk
  - be-lock
lifecycle: permanent
createdAt: '2026-12-26T17:06:42.049Z'
updatedAt: '2026-12-30T04:05:58.329Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
  - id: trade-review-2026-12-26-11-19-pst-avax-long-42-trailed-out-c-76b0e313
    type: related-to
  - id: trade-review-2026-12-26-15-46-pst-strk-long-44-be-locked-out-a2c737f8
    type: related-to
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: related-to
memoryVersion: 1
---
Report-only review of STRK long trade 43, dry run, rules v3. Window is this one round trip: opened 2026-12-26 16:38:15 UTC (08:38 PST), closed 2026-12-26 16:56:02 UTC (08:56 PST), about 8 minutes before the 09:03 PST review. Sources: tradesv3.dryrun.sqlite and orders, journal cycle a0bb8779ac11 plus the close row on cycle a2844af6fe3b, stop_events.jsonl, desk_state.json, DeskStrategy.py, and the STRK 1m archive through 17:01 UTC. Nothing was changed.

Headline: 1 faded long, net -0.172 USDC (close_profit -0.069% on margin), gross price result +0.496 USDC, round-trip taker fees 0.668 USDC, funding 0.0. Price result +0.068R at the fill, stored peak +0.54R (max_rate 0.06012), stored MAE -0.27R (min_rate 0.05964), hold 17 min 47 sec. DB exit_reason trailing_stop_loss is Freqtrade's label for a tightened custom stop; the stop log event is be_lock. One loss, so profit factor is not meaningful.

Why negative with BE lock armed: the lock armed correctly at 16:53:46 UTC when peak_r was 0.507, moving the stop from 0.05920798 to 0.05988372 (entry 0.0598 times 1 + 0.0009 round-trip fee + 0.0005 cushion). DB stop 0.05989 is that price rounded up to the 5-decimal tick. Peak never reached the 0.7R trail arm, so there was no trail. The 16:55 UTC 1m bar had low 0.05993 and close 0.05995, above the stop. The 16:56 UTC bar opened at 0.05984 (flat OHLC 0.05984), gapping through the 0.05989 stop, so the simulated stop-market filled at 0.05984, 0.073% below the lock. Breakeven after 0.09% round-trip fees was 0.05985382; the fill was 0.00001382 below it. The 0.05% cushion was exceeded by 0.023%, giving gross +0.496 less fees 0.668 = -0.1717 USDC (-0.023R). At the exact lock price the net would have been +0.371 USDC (+0.05R).

Be-lock history context: XPL 17 lost -0.46 USDC on the pre-fix fee-only lock; XPL 18 and DYM 38 had the 0.05% cushion and closed positive. DeskStrategy.py line 91-93 comment says observed dry-run overshoot was about 0.04-0.15%, so the 0.05% buffer only covers the low end. This STRK event at 0.073% is the first post-fix negative BE lock found in the DB.

Plan match: technician wanted a short in zone 0.0603-0.0607 with a 0.99% stop in trend_down; fade fd=1 flipped it long with target 0.06171. Fill 0.0598 was below the quoted zone (about 0.84R below zone low). Stop 0.0099, leverage 3 (exchange max 5), margin 247.38 USDC, risk 7.35 USDC, all matched the risk approval. Equity 9895.25, 1 prior AVAX long open, so 2 of 4 positions and 2 longs at the per-side cap. Backtest 184 trades, win rate 31.0%, PF 1.04, expectancy +0.031%, max DD 0.28%, Sharpe 1.10, avg duration 120 min, no WF/MC, primary_share null. Sentiment +0.6. Committee agree at 0.6 confidence, leverage 3; prose mentions 5x liquidation distance while decision and fill are 3x. Daily loss lock off. trade_context shares cycle a0bb8779ac11 with the entry tag; close row exists at 17:03:24 UTC on cycle a2844af6fe3b.

Forward path: close refresh ran (manifest 17:03:24, STRK last bar 17:01 UTC, no gap). Bars after exit: 16:57 0.05990/0.05984, 16:58 0.05973 flat, 16:59 0.05977, 17:00 0.05974-0.05985 close 0.05984, 17:01 0.05991-0.06019 close 0.06015. The 30-minute horizon job is due 17:27:17 UTC (09:27 PST), not yet due; the forward 30m tail is incomplete and not a permanent gap.

Counterfactual: exact lock fill +0.371 USDC (+0.05R); fill 0.05984 -0.172 (-0.023R). A trail was not armed; a hypothetical 0.45% trail from peak 0.06012 is 0.05984946, which the 16:56 gap open 0.05984 was already below, so it would have filled at the same 0.05984; an ATR trail (peak - 0.00037 = 0.05975) would have triggered later in the 16:58 dip near 0.05973, worse. A 0.15% cushion would put the lock at 0.05994352 and the 16:55 low 0.05993 would have triggered it, about +1.11 USDC net; a 0.10% cushion (0.05991362) would still have gapped through and lost the same -0.172.

Anomaly pass: trade 43 is not a logic bug. The BE lock armed and tightened as coded; the negative rPNL is a stop-fill gap through the 0.05% cushion, not a rule that failed. Recommendation only, not applied: if the desk wants the BE lock to stay net-positive across the observed 0.04-0.15% overshoot range, consider raising be_slippage_buffer from 0.0005 toward 0.0015 in DeskStrategy.py; otherwise accept that gaps can produce a small negative result. No buffer guarantees a fill. No change applied.

Epoch: 2026-12-26 16:38-16:56 UTC, rules v3, count 1, net -0.172 USDC, win rate 0, decision no change (recommendation for operator: consider larger BE cushion).
