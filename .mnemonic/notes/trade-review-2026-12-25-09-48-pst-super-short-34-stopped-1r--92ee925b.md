---
title: 'Trade review 2026-12-25 09:48 PST: SUPER short 34 stopped -1R under rules v3'
tags:
  - freqtrade
  - desk
  - trade-review
  - super
  - stop-loss
lifecycle: permanent
createdAt: '2026-12-25T17:59:47.307Z'
updatedAt: '2026-12-25T21:11:04.838Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-25-08-10-pst-super-short-33-closed-32s--2338fb96
    type: related-to
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: trade-review-2026-12-25-13-09-pst-super-short-35-trailed-out-2dde22e9
    type: related-to
memoryVersion: 1
---
Single-trade review of dry-run AI perps desk trade 34 under rules v3. Window: 2026-12-25 17:11:21 to 17:48:41 UTC (09:11:21 to 09:48:41 PST), report about 17:56 UTC. Report only; no files changed, no restart, no changelog.

## Sources used

- `tradesv3.dryrun.sqlite`: trade 34 and orders 78 (sell open) and 79 (buy stop-loss close).
- `user_data/desk/journal.jsonl` lines 9-17 (active file, rules_version 3; no archive rows for this trade), `user_data/desk/stop_events.jsonl` line 183, and `user_data/desk/desk_state.json`.
- `user_data/data/archive/hyperliquid/1m/SUPER.parquet`: 23,048 rows, coverage ends 2026-12-25 17:02 UTC, so missing all trade-lifetime and post-exit bars. `user_data/logs/desk-bot.log` confirms stop detection/fill.

## Trade 34 facts

- SUPER/USDC:USDC short, 7,361 SUPER, 3x leverage, margin 248.0657 USDC, notional ~744.20, tag `desk:ff0dad8e649a:sl=0.0197:fd=1` (faded setup, fd=1).
- Entry 0.1011, close 0.10304, 1R price 0.00199167, initial/exit stop 0.10309167 (stored 0.10309), tick-rounded fill. Hold 37m20s.
- Realized net -14.95654354 USDC (-6.03% on margin); price PnL -14.28034; realized fee drag 0.67620 (0.045% notional both legs); DB row fee fields are 0.11163 open + 0.34131 close; funding 0.0.
- Peak R 0.030 (min_rate 0.10104); MAE 1.019R (max_rate 0.10313); exit R -0.974 price, about -1.02R net. Max_rate 0.10313 > stop 0.10309167 confirms the mark traded through the stop; stop market request 0.10313 filled average 0.10304 (better than stop).
- Exit reason stop_loss. `stop_events.jsonl` has only the initial event at 0.10309167; no be_lock or trail. Peak 0.030R < BE lock 0.5R and trail arm 0.7R, so unchanged initial stop is correct. No scale-out (1R not reached), TP 7R not reached, stale 90m/max-hold 48h not reached, and fd=1 skips desk_signal_flip as designed.

## Desk context at entry

- Technician original long 0.101-0.102, stop 1.97%, targets 0.106/0.11/0.116, confidence 0.7; fade applied to short with target 0.097, fd=1.
- Backtest: 66 trades, WR 40.9%, PF 1.24, expectancy +0.29%, Sharpe 2.32, primary SUPER only 4 trades (6.06% share, 75% WR), walk-forward stable, MC prob_positive 71.35%, prob_ruin 40.15% (borderline). Sentiment 0.0 neutral, no headlines.
- Committee agree at 3x, conf 0.65, stop 0.0197. Risk approved: requested 3x = exchange max 3x, margin 248.12717, risk_amount 14.66432, no violations. Actual fill margin 248.0657 matches within rounding. Per-position margin cap is 2.5% equity (~248) under the 10% total / 4-position envelope; committee size_hint of ~992 margin ignored the per-position cap, but the risk guard sized it correctly.

## Anomaly pass and counterfactual

- Outcome classification: strategy lost money while following its knobs, not an execution logic bug. The stop hit a real mark (stored max_rate) and all exit/stop preconditions agree.
- Logic/audit bug in journal metadata: `trade_context` for trade 34 is written with outer cycle `fff7ec532b3a` instead of candidate cycle `ff0dad8e649a` used in the entry tag/execute/risk rows. Same mismatch appears across prior trades. Cause: `desk/orchestrator.py` around line 1103 passes outer `cycle_id` to `journal_trade_context`; recommend passing `action.get("cycle_id") or review.get("cycle_id")` so the documented enter-tag cycle join works, with a regression test. Not applied.
- No `close` journal row yet because the last cycle ended 17:20:49 UTC, before the 17:48:41 close; `sync_closes` will add it on the next cycle. Not a bug.
- Counterfactual: peak 0.030R never reached 0.25R (0.100602), 0.5R (0.100104), or 0.7R (0.099706), so BE lock/trail at current or typical higher thresholds would not change the outcome. Any lock at or below 0.03R would have armed only after tiny noise; not recommended. Forward-path horizon after stop (30m to 18:18 UTC) cannot be evaluated: 1m archive ends 17:02 UTC; bars for 17:03-17:56 UTC are missing, including the whole trade and post-exit window.

## Epoch record

- Rules v3 window: 1 closed trade, net -14.96 USDC, PF n/a (0 wins), win rate 0%, avg -0.974R price / -1.020R net, short 1 / long 0; descriptive only.
- Epoch-001 stays open: eligible closed since 2026-12-19 20:03 PST is n=31 (trades 4-34, excluding force_exit test and baseline trades 2-3), PF 0.90R, win rate 61.3%, net -110.55 USDC, avg -0.040R. Pre-review (<n=100, <6 weeks), no action.
