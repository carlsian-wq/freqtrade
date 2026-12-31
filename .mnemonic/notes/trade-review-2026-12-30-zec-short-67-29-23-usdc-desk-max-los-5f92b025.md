---
title: >-
  Trade review 2026-12-30: ZEC short #67 -29.23 USDC desk_max_loss, -1.351R net,
  knobs followed
tags:
  - freqtrade
  - desk
  - trade-review
  - zec
  - desk-max-loss
  - stop-overshoot
  - journal-v7
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-30T22:23:44.913Z'
updatedAt: '2026-12-31T17:44:05.954Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-xpl-short-66-23-22-usdc-0-710r-net-t-aabd3485
    type: follows
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: standing-watch-desk-max-loss-exit-priority-and-committee-evi-6e96cb88
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-30: ZEC short #67 -29.23 USDC, first desk_max_loss, knobs followed

Window: trade #67 only, opened 2026-12-30 21:15:27 UTC (13:15 PST), closed 2026-12-30 22:11:13 UTC (14:11 PST), hold 55.77 min. Dry run, rules v7, fade fd=1, Epoch 001 v7. Sources: tradesv3.dryrun.sqlite (trades/orders), active user_data/desk/journal.jsonl (623 v7 rows; decision cycle 865fe8b2e91c, close row cycle 136ec2ea313c), journal check --include-archive OK (8,614 lines across 6 archives + active), user_data/desk/stop_events.jsonl, desk_state.json (daily_locked false), epoch-001.md, ZEC 1m parquet, DeskStrategy.py and Freqtrade should_exit ordering.

## Headline

- 1 closed round trip, ZEC/USDC:USDC short: net -29.23390441 USDC, 0/1 wins, PF 0.00. Gross R -1.3202R, net R -1.3512R (1R price 27.738832; risk 21.636289 USDC), MFE +0.2596R, MAE stored 1.2632R. Fees stored 0.45743490 USDC (open 0.11114532 + close 0.34628958), funding +0.00942113 USDC.
- Entry 0.78 ZEC short @949.96 (requested 949.87), stake 246.9896 USDC, 3x, notional 740.9688. Exit @986.58 (requested 985.0), close_profit_abs -29.23390441. No scale-outs; one market entry and one market exit.

## Decision and plan match

- Technician ZEC long, zone [955, 959], stop_distance 0.0292, targets [985, 1015], confidence 0.85; fade applied -> short, target 929, fd=1. Backtest 87 trades, win rate 55.2%, PF 1.324, expectancy 0.003989, Sharpe 4.296, walk-forward stable (consistency 1.0), Monte Carlo P(profit) 0.854 (borderline); passed the PF/Sharpe/MC/WF gate. Sentiment -0.7 (bullish headlines argue against short; advisory). Committee agree 0.85; risk approved 3x (<=5 desk, <=10 exchange), margin 248.57238551, risk_amount 21.77494097, violations []. Account equity 9942.90, open positions 1, open short 1; daily lock false.
- Plan side/stop matched: short = faded side, stop distance 0.0292; initial stop 949.96 * 1.0292 = 977.698832 (DB rounded 977.69; stop_events initial matches). Leverage 3x and sizing inside envelope. Peak 0.2596R never reached 0.5R BE lock or 0.7R trail, so stop_events has only the initial event; no BE/trail/scale-out.
- Entry guard: stored pre-execute mark 958.91, archive_age_min 5.4 (limit 10.0), zone_drift 0.0, mark inside zone. Actual fill 949.96 was 0.53% below zone low 955.0 and 0.93% below the stored mark; for a short that is adverse slippage. The 1m snapshot was 5.4 min old and the market had already moved toward 950 by 21:15:27; order filled near its requested 949.87. This is slippage / a snapshot-age limitation within the v6+ guard, not an aged review snapshot or guard bypass.

## Exit and anomaly pass

- Exit reason desk_max_loss (first seen in DB). At 22:10 UTC high was 973.00 (below stop); the 22:11 UTC 1m bar opened 973.18, high 989.72, low 973.18, close 979.22. The 1R stop at 977.698832 was traded through quickly. Custom exit triggers at r_now <= -1.2R (price 983.246598); Freqtrade should_exit evaluates custom_exit before the stop-loss check, so the exit was labeled desk_max_loss with requested 985.0, filled 986.58 at 22:11:13 UTC. Fill is inside the 22:11 bar range.
- Exit slippage: fill 986.58 is 0.160% beyond requested 985.0 (~1.23 USDC) and 0.908% beyond nominal stop 977.698832 (~6.93 USDC, ~0.320R). It is still a loss that followed the knobs: the mark traded through stop and max-loss, and the max-loss backstop caught a fast spike. No logic bug found; desk_max_loss label over stop_loss is Freqtrade callback precedence on a tick that gapped past both levels.
- Standing watch (stop-market overshoot): #67's 0.908% beyond nominal stop is the largest observed so far versus #66 trail 0.1035% and v7 BE locks 0.033-0.046%; fill vs requested was 0.160%. Keep on the watch ledger; no change applied.
- Recommendation: no config/strategy change now. If adverse entry-snapshot fill or max-loss overshoot recurs, consider tightening max_snapshot_age_min and reviewing local stop/market-exit execution; report only today.

## Counterfactual

- Peak stored 0.2596R is below BE lock 0.5R and trail 0.7R, so repricing at the current lock/trail settings yields no BE or trail stop and no repricing path. A hypothetical BE lock at 0.25R would have armed near the low and could have exited near breakeven, but that is a knob change not in force.
- Post-exit 1m archive has only 1 completed bar (22:12 UTC): open 980.24, high 984.80, low 979.00, close 982.57. Versus exit 986.58, low was +0.273R favorable to a short; high was still -0.064R below exit. The 30m horizon is incomplete (1/30 bars); later bars are missing because the 30m archive-watch refresh (~22:42 UTC) has not run. Not a permanent gap.

## Epoch 001 v7 record

- Running sample now n=6 valid closed round trips (#61, #62, #63, #64, #66, #67; #65 SUPER and #68 UNI still open): net -4.22580461 USDC, PF 0.8625 (gross wins 26.4971 / gross loss 30.7229), win rate 66.7% (4/6), avg net R -0.0851R, cumulative net R -0.5105R, max DD 1.3512R, avg peak-to-exit giveback 0.5346R.
- Fewer than 30 closed trades: descriptive only, no action; Epoch 001 v7 card stays open (review at n=100 or 6 weeks).

Report-only review; no config, strategy, journal, state or bot changes. Memory note is the only write.
