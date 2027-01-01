---
title: 'Trade #79 ZEC short review - desk_max_loss -1.4596R - 2026-12-31'
tags:
  - freqtrade
  - desk
  - trade-review
  - zec
  - rules-v9
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-31T17:33:25.371Z'
updatedAt: '2027-01-01T19:32:26.949Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-31-pump-short-78-28-07-usdc-0-569r-trai-00f651c6
    type: related-to
  - id: trade-review-2026-12-31-hype-short-77-19-64-usdc-0-590r-trai-c7efa434
    type: related-to
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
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
# Trade #79 ZEC short review - desk_max_loss -1.4596R

**Reviewed:** 2026-12-31 (report only; no config, strategy, journal, state, or changelog edits; no bot restart)
**Window:** 2026-12-31 17:09:21-17:25:52 UTC (09:09-09:25 PST), dry run
**Bottom line:** V9 entry was clean and execution matched the plan; the trade was the first v9 loss under `desk_max_loss`. Net **-12.93414 USDC (-1.4596R)**. Active v9 Epoch 001 is now **n=6: net +57.31069 USDC, PF_R 2.1377, win 5/6 (83.33%), avgR +0.2768R, maxDD_R 1.4596R**. Decision remains descriptive only; no knob or sizing change.

## Trade #79 setup and scorecard

- Pair **ZEC/USDC:USDC**, short, **faded** (`fd=1`) from technician long, cycle `c4de63dc40e5`, tag `desk:c4de63dc40e5:sl=0.0120:fd=1`, rules v9.
- Opened 2026-12-31 17:09:21.442 UTC at **1011.6**; closed 17:25:52.462 UTC at **1028.4** (requested 1026.7); hold **16.52 min**.
- Size **0.73 ZEC**, margin/stake 246.156 USDC, **3x** leverage, notional 738.47 USDC, liquidation 1270.9, funding 0.0, fee 0.045% each side.
- 1R = `1011.6 * 0.012 = 12.1392` price / **8.861616 USDC**; approved risk amount 8.92826 (planning), journal risk amount approved 8.92826471, margin 248.00735.
- **Net -12.93414 USDC (-1.459569R)**; gross -12.264; fees **0.67014** (2 fills x 0.045%); funding 0.0. DB fee columns under-report fees; sum order costs x 0.00045 is authoritative.
- MFE/peak **0.2636R** (min_rate 1008.4); MAE **1.2439R** (max_rate 1026.7); actual exit price **-1.3840R**; peak-to-exit giveback **1.7232R**.
- Exit reason **desk_max_loss**; no scale-out; no stop loosening. DB stop_loss 1023.7; initial_stop_loss 1045.3 was the 10% leverage guard, not the desk stop.

## Entry decision and v9 guard checks

- Technician: long confidence 0.68, zone [1009.4,1015.0], stop 0.012, targets [1044,1065]; faded to short target 980.4.
- Backtest: 80 trades, WR 0.35, PF 1.1639, expectancy +0.0013504, maxDD 0.0031825, Sharpe 1.9202, low_sample false, primary share 0.10, primary ZEC block 8 trades / WR 0.375 / expectancy +0.0005957.
- Walk-forward **mixed** (consistency 0.5; windows 2 and 4 negative; verdict mixed). Monte Carlo prob_positive 0.6665, prob_ruin 0.2125, verdict borderline.
- Sentiment **-0.6** for side short; summary explicitly bullish/strong uptrend, undermines short thesis.
- Committee: **agree**, confidence 0.65, mark 1009.4, archive_age 1.2 min, zone_drift 0.0, account equity 9920.2941, open positions 0. Reasons included sentiment -0.6 as "bearish, aligned with the short" and walk-forward "mixed, not fragile".
- Risk guard: approved true, leverage 3.0, margin 248.00735302, risk_amount 8.92826471, violations [].
- V9 pre-execute refresh at 17:09:20 added bars through 17:08; execute mark 1011.7, archive_age 0.3 min, zone_drift 0.0; fill 1011.6 inside zone [1009.4,1015.0], 0.01% below mark; trade_context stores mark 1011.7 and open_rate 1011.6. Clean v9 entry.
- Stop path: initial stop_events row at 17:09:21.75655 stop **1023.7392** (=1011.6*1.012); no later stop events. Peak 0.2636R < 0.5R BE lock and < 0.7R trail; target 980.4 not reached. No BE/trail violation.

## Exit mechanics and counterfactual

- Bot log 17:25:51.261 detected `custom_exit`; exit order tag and DB exit_reason **desk_max_loss**; requested 1026.7, filled 1028.4 at 17:25:52.462. ZEC 17:25 1m bar: O1020.1 H1029.1 L1017.9 C1025.9 (bar overlaps exit).
- `DeskStrategy.custom_exit` returns `desk_max_loss` when r_now <= -1.2R (max_loss_r=1.2), with comment that the resting stop should fire at -1R and this covers a failed stop. `stoploss_on_exchange=False`. At requested 1026.7 r_now ~ -1.244R; requested net ~ -1.3195R; actual fill added ~0.14R slippage to net -1.4596R.
- Freqtrade exit selection: `should_exit` appends custom_exit before stoploss; `_check_and_execute_exit` executes first flagged exit. The stop at 1023.7 had been crossed and stoploss condition was true on the same tick, but `desk_max_loss` won the label/order priority. Both would have used the same current market rate; the deeper loss is from fast move + polling/market fill slippage, not from different exit price at that tick.
- If stop had filled at 1023.7: gross ~ -1.0R, fees 0.0756R, net ~ **-1.0756R** (about -9.50 USDC) vs actual -1.4596R.
- Forward archive path: last stored bar 17:27 UTC; post-close bars 17:26 O1026.0 H1028.4 L1025.5 C1026.4; 17:27 O1026.7 H1027.7 L1022.7 C1024.6. Versus exit 1028.4: max favorable +0.4696R (low 1022.7), max adverse 0.0R (high 1028.4 equals exit), last close +0.3130R. 17:25 bar overlaps exit and is excluded.
- +30m/+60m forward bars not yet available: archive_watch has a pending horizon job for trade 79/ZEC due **2026-12-31T17:57:07.462Z**, attempts 0. Expected pending event, not a permanent gap.
- Journal close row for #79 was not yet written at review time (last row ts 17:14:12 UTC; close at 17:25:52); expected at next hourly loop (~18:01 UTC), not a bug.

## Anomaly pass

1. **#79 exit priority/label - logic bug (exit-selection order), plus execution slippage.**
   - `custom_exit` is checked before `stop_loss` in `interface.should_exit`, and `freqtradebot._check_and_execute_exit` takes the first flagged exit. Because `desk_max_loss` fires at <= -1.2R after price already crossed the -1R stop, it preempts and labels the exit `desk_max_loss` even though the stop condition was met. Report as `desk_max_loss` when the stop didn't fail is misleading for review/analytics.
   - Loss beyond -1R came from price moving through 1023.7 between polls and the market fill printing 1028.4. Recommend (do not apply): give STOP_LOSS/TRAILING priority over custom_exit (or skip `desk_max_loss` when stoplossflag is set), and evaluate exchange-side stops or tighter stop monitoring if slippage beyond 1R is unacceptable.
2. **#79 committee evidence errors - agent reasoning/contract bug, no sizing effect.**
   - Sentiment score is side-relative: negative argues against the side. The sentiment agent scored -0.6 with a bullish ZEC summary that explicitly undermines the short; committee said "bearish, aligned with the short" (sign inversion). Committee doc also has a veto condition when sentiment is strongly against the side, so -0.6 should have triggered a veto discussion.
   - Committee said walk-forward "mixed, not fragile"; the committee doc says mixed is not "not fragile" and never upgrade a verdict. Backtest verdict was mixed.
   - Committee `size_hint` math is inconsistent: ~20.5 ZEC / ~20.7k notional at 3x is ~6.9k margin (6.9% of 9.9k equity), while citing 2.5% equity = $248 risk; the risk guard ignored size_hint and approved 248.01 margin, 8.93 risk amount. Recommend (do not apply): tighten committee prompt/validation for sentiment sign, walk-forward wording, and size_hint arithmetic.
3. **#79 loss itself - strategy loss following knobs, not a stop/max-loss rule breach.** The mark traded through the stop; peak stayed below BE/trail arming thresholds; v9 entry guards and sizing envelope held. Do not change knobs based on one loss.

## Epoch record - Active Epoch 001 v9 (descriptive only)

- **Window:** opened 2026-12-30 PST; active card `user_data/desk/epochs/epoch-001.md`; review at n=100 valid closed round trips or 6 weeks.
- **Closed sample:** n=6 (#74, #75, #76, #77, #78, #79), all v9-origin. #72-#73 are v8-origin and excluded.
- **Net:** +57.31069218 USDC; **gross** +63.33319; **fees** 6.18266572; **funding** +0.16016789.
- **Win rate:** 5/6 (83.33%); **PF_R 2.1377** (from infinity at n=5 to 2.1377 after first loss); avg R **+0.2768R**; max DD_R **1.4596R**; avg peak-to-exit giveback **0.6559R**; sum R +1.6605R.
- Per-trade netR: #74 +0.8362R, #75 +0.9949R, #76 +0.1305R, #77 +0.5897R, #78 +0.5688R, #79 -1.4596R.
- Exit mix: #74-#78 trailing_stop_loss (#74 and #75 with partial_exit scale-outs), #79 desk_max_loss.
- **Decision:** Descriptive only under 30 closed trades; no threshold read, no sizing or knob change. Keep v8 funding-aware BE lock and v9 freshness guard intact. No live trading enabled.

## Sources

- `tradesv3.dryrun.sqlite`: trades #74-#79, orders (ids 172/173 for #79).
- `user_data/desk/journal.jsonl`: active v9 rows, #79 cycle c4de63dc40e5 rows 640-650.
- `user_data/desk/stop_events.jsonl`: only initial stop 1023.7392 for #79.
- `user_data/desk/archive_watch.json`: pending horizon job due 17:57:07Z.
- `user_data/desk/desk_state.json`: day 2026-12-31, day_start_equity 9866.71472147, daily_locked false.
- `user_data/desk/epochs/epoch-001.md`.
- `user_data/data/archive/hyperliquid/1m/ZEC.parquet`: 31,712 rows, last bar 17:27 UTC.
- `user_data/logs/desk-bot.log`: exit detected 17:25:51.261 custom_exit; fill 17:25:52.462.
- `user_data/strategies/DeskStrategy.py` (custom_stoploss, custom_exit lines 430-459, max_loss_r=1.2); `freqtrade/strategy/interface.py` exit order; `freqtrade/freqtradebot.py` exit execution.
- `.opencode/agents/desk-committee.md`, `.opencode/agents/desk-sentiment.md`.
