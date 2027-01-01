---
title: >-
  Trades #80-#81 PUMP short review - trailing_stop_loss + stop_loss, net +1.79
  USDC, v9 n=8 - 2027-01-01
tags:
  - freqtrade
  - desk
  - trade-review
  - pump
  - rules-v9
  - epoch-001
  - stop-loss
  - trailing-stop
  - committee
lifecycle: permanent
createdAt: '2027-01-01T17:28:25.414Z'
updatedAt: '2027-01-01T19:32:26.403Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: standing-watch-desk-max-loss-exit-priority-and-committee-evi-6e96cb88
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: trade-review-2026-12-31-pump-short-78-28-07-usdc-0-569r-trai-00f651c6
    type: related-to
  - id: trade-82-near-short-review-trailing-stop-loss-11-33-usdc-v9--a92f33d6
    type: related-to
  - id: trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502
    type: related-to
memoryVersion: 1
---
# Trades #80-#81 PUMP short review - trailing_stop_loss + stop_loss, net +1.79 USDC, v9 n=8

**Reviewed:** 2027-01-01 (report only; no config, strategy, journal, state, or changelog edits; no bot restart)
**Window:** 2027-01-01 15:36:48-16:10:42 UTC (07:36-08:10 PST), dry run
**Bottom line:** Window net **+1.79192 USDC** across two PUMP shorts (#80 trailing stop profit, #81 stop-loss loss). Entries and v9 guards were clean. Active v9 Epoch 001 is now **n=8: net +59.10262 USDC, PF_R 1.4215, win 6/8 (75.00%), avgR +0.1386R, maxDD_R 2.0114R**. Watch hits: #81 committee walk-forward wording upgrade ("mixed not fragile") and size_hint arithmetic error; #81 small stop overshoot 0.0541% / 0.4053 USDC / 0.0641R; no desk_max_loss exit in this window. Descriptive only; no knob or sizing change.

## Window scorecard

- Trades #80 and #81, both PUMP/USDC:USDC short, both faded (`fd=1`) from technician long, v9 rules.
- Count 2; net **+1.79192352 USDC**; gross +3.57396300; fees 1.78203948; funding 0.00000000.
- Win rate 1/2 (50.00%); PF_R **0.52855** (0.618656 win R / 1.170474 loss R); net-USDC profit factor 1.2422 (+9.19142 / -7.39950); avgR -0.2759R; sumR -0.5518R; avg peak-to-exit giveback 0.7932R.
- Long/short split: long 0, short 2/2. Funding 0 for both (holds under 12 minutes).

| Trade | Pair/side | Exit | Net USDC | NetR | Peak R | MAE R | Hold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #80 | PUMP short, cycle 9490e6845d2e | trailing_stop_loss | +9.19142135 | +0.618656R | 1.0345R | 0.0660R | 11.83m |
| #81 | PUMP short, cycle 4b225d27c022 | stop_loss | -7.39949783 | -1.170474R | 0.0000R | 1.0641R | 3.98m |

## Exit-reason table

| Exit reason | Count | Net USDC | Peak R | Hold |
| --- | ---: | ---: | ---: | ---: |
| trailing_stop_loss | 1 | +9.19142135 | 1.0345R | 11.83m |
| stop_loss | 1 | -7.39949783 | 0.0000R | 3.98m |

## Trade detail and entry/v9 checks

### Trade #80

- Tag `desk:9490e6845d2e:sl=0.0120:fd=1`; opened 15:36:48.189 UTC at 0.003786 (requested 0.003787); closed 15:48:37.729 UTC at 0.003767 (requested 0.003767). 5x leverage; initial stake/margin 247.618030 USDC; entry notional 1238.090148; final remaining 163509 PUMP.
- 1R = 0.003786 * 0.012 = 0.000045432 price = **14.85708178 USDC**. Fees from fills x 0.045% = 1.10964565; gross +10.30106700; net **+9.19142135 USDC (+0.618656R)**. DB trade-row fee_open_cost is stake-based and under-reports; close_profit_abs reconciles with full order fees.
- Orders: entry 174 sold 327018 @ 0.003786 cost 1238.090148; partial exit 175 bought 163509 @ 0.003742 (req 0.003741) at 15:46:08.066 cost 611.850678; final exit 176 bought 163509 @ 0.003767 at 15:48:37.729 cost 615.938403.
- Technician long zone [0.003785,0.003795], stop 0.012, confidence 0.72, faded to short target 0.003661. Backtest 107 trades, PF 1.1599, Sharpe 2.35, expectancy +0.001430, WF verdict stable, MC P(profit) 0.69. Sentiment -0.1 (side-relative: mildly against short). Committee agree 0.62, leverage 5. Risk approved margin 247.68399952, risk_amount 14.86103997.
- Execute mark 0.003801, archive_age 0.8 min, zone_drift 0.001581, fill 0.003786 inside zone; trade_context stores open_rate 0.003786 next to mark. Clean v9 entry.
- Stop path: initial 0.00383143; trail 15:44:31 peak 0.726R stop 0.00377691; 15:45:31 peak 0.946R stop 0.00377193; 15:46:06 peak 1.013R stop 0.00376893. Scale-out once at ~1.013R (partial_exit half at 0.003742). Stop floor after scale-out satisfied; final trail tightened with new min_rate 0.003739 / stored peak 1.0345R to DB stop_loss 0.003767 (about a 0.027% tightening, below the 0.05% stop_events logging threshold; fill matched DB stop). No stop loosened.

### Trade #81

- Tag `desk:4b225d27c022:sl=0.0085:fd=1`; opened 16:06:43.701 UTC at 0.003759; closed 16:10:42.512 UTC at 0.003793 (requested 0.003793). 3x leverage; stake/margin 247.913568 USDC; notional 743.740704; amount 197856 PUMP.
- 1R = 0.003759 * 0.0085 = 0.0000319515 price = **6.32179598 USDC**. Fees 0.67239383; gross -6.72710400; net **-7.39949783 USDC (-1.170474R)**.
- Orders: entry 177 sold 197856 @ 0.003759 cost 743.740704; exit 178 bought 197856 @ 0.003793 cost 750.467808.
- Technician long zone [0.00375,0.00377], stop 0.0085, confidence 0.65, faded to short target 0.003601. Backtest 137 trades, PF 1.1539, Sharpe 2.79, expectancy +0.001099, WF verdict mixed (gate passes; not fragile), MC P(profit) 0.696. Sentiment -0.2 (mildly against short). Committee agree 0.60, leverage 3. Risk approved margin 247.91378505, risk_amount 6.32180152.
- Execute mark 0.003758, archive_age 0.7 min, zone_drift 0.0, fill 0.003759 inside zone; trade_context stores open_rate 0.003759 next to mark. Clean v9 entry.
- Stop path: initial stop_events row 16:06:43.958 stop 0.0037909515 (=0.003759*1.0085); peak stayed 0R, so no BE lock, trail, or scale-out. Exit labelled **stop_loss**, not desk_max_loss: gross r_now at fill 0.003793 was -1.064R, above the -1.2R custom_exit max-loss trigger. 16:10 1m bar high 0.003798 confirms stop crossed; no exit-priority race.

## Standing watches

### Stop-market fill overshoot watch

- #81 nominal stop 0.0037909515 -> requested/fill 0.003793 in dry run = **0.0541% / 0.4053 USDC / 0.0641R** overshoot. Requested vs fill same. This is a small overshoot in line with recent normal stop/trail fills.
- #80 final trailing stop: DB stop_loss 0.003767 -> fill 0.003767 = **0.000% / 0 USDC / 0R** overshoot. Last logged stop_events row was 0.00376893 (new low 0.003739 tightened trail slightly below the 0.05% logging threshold); vs that last logged value the fill was 0.0512% favorable, not an overshoot.
- Frequency context: last 9 stop/trail/desk_max_loss exits (#73-#81) had 6/9 positive overshoot; avg positive overshoot ~0.111%, max 0.455% (#79 desk_max_loss). Excluding #79, 5/8 had positive overshoot, avg ~0.042%, max 0.086% (#73). No PUMP clustering; #78 PUMP trail was favorable, #80 zero, #81 small.

### desk_max_loss exit-priority watch

- No `desk_max_loss` exits in #80/#81. #81 exited `stop_loss`; gross -1.064R never reached the -1.2R custom_exit max-loss threshold, so there was no same-tick label preemption or stop-race. No new occurrence.

### Committee evidence watch

- #80: sentiment -0.1 (side-relative negative = mildly against short) was described as "not strongly short-against" (correct, no sign inversion). WF "stable" matches stored verdict; MC P(profit) 69%, PF 1.16, Sharpe 2.35, expectancy +0.14%, maxDD 0.29% all match. size_hint arithmetic internally correct (~991 USDC margin at 5x = ~4954 notional = ~1.31M PUMP at 0.003791, ~59 USDC risk = ~0.6% equity) but quotes the 10% total-margin cap vs risk guard's 2.5%-equity per-slot margin (247.68 margin, 1238 notional, 14.86 risk); no sizing impact.
- #81: sentiment -0.2 not cited by committee; no sign inversion. MC P(profit) 69.6%, PF 1.154, Sharpe 2.79, expectancy +0.11% match stored output. **WF wording upgrade recurrence:** verdict stored "mixed", committee wrote "WF mixed not fragile" (committee doc explicitly says mixed is not "not fragile"; known recurrence after #75/#76/#79). **size_hint arithmetic error:** "~9.7k margin near the 10% cap" is wrong (9.7k margin is ~98% of equity vs ~992 USDC 10% cap), and proposed ~2.9k notional / ~980 USDC margin vs risk guard's approved 247.91 margin / 743.74 notional / 6.32 risk. The 29.2k notional from 2.5% equity risk at 0.85% stop is correct, and the risk guard ignored size_hint and sized independently. No entry/sizing effect; decision/envelope valid.

## Counterfactual and forward paths

- #80 post-exit bars, full archive coverage: 30m (15:49-16:18, 30 bars) low 0.003747, high 0.003908, last 0.003900 = favorable +0.440R / adverse 3.104R / last -2.928R from short exit; 60m (15:49-16:48, 60 bars) low 0.003747, high 0.003958, last 0.003877 = +0.440R / 4.204R / -2.421R. Exit protected profit.
- #80 scale-out counterfactual: without scale-out and same final exit, net would be ~+5.10 USDC (+0.343R) vs actual +9.19 (+0.619R); scale-out added ~+4.09 USDC / +0.275R. Mechanical 0.5x ATR trail reprice from stored peak 1.0345R would have exited remainder near 0.0037535, ~+11.41 USDC (+0.768R), but this is one trade and not a tuning signal.
- #81 exact-stop counterfactual: fill at nominal 0.0037909515 would be gross -1.000R / net ~-1.106R (-6.99 USDC) vs actual -1.1705R (-7.40); overshoot cost 0.0641R (~0.405 USDC).
- #81 post-exit: 30m (16:11-16:40, full 30 bars) low 0.003784, high 0.003958, last 0.003898 = favorable +0.282R / adverse 5.164R / last -3.286R; 60m (16:11-17:10) only 54/60 bars through last stored bar 17:04 UTC, missing 17:05-17:10; same low/high, last 0.003923 = -4.069R. `archive_watch.json` seen includes 80/81 and jobs is empty; missing tail not yet archived, not a trade bug, next refresh can fill.

## Anomaly pass

1. **#81 committee evidence errors - agent reasoning/contract issue, no sizing/execution effect.** WF wording upgraded "mixed" to "mixed not fragile" (repeat watch hit); size_hint arithmetic mislabels 9.7k margin as near 10% cap and differs from risk guard allocation, which ignored it. Recommend (do not apply): tighten committee prompt validation for exact WF verdict wording and size_hint arithmetic; keep report-only watch.
2. **#81 stop overshoot - execution/slippage, not a logic bug.** 0.0541% / 0.4053 USDC / 0.0641R through nominal stop; small, dry-run fill, no requested-vs-fill slippage. Continue stop-market watch; no config change.
3. **#81 loss - strategy followed knobs, not a rule breach.** Stop crossed and fired correctly at stop_loss; max_loss not triggered; v9 entry clean. Do not change knobs on one loss.
4. **#80 trailing exit/scale-out - followed knobs, no stop loosening.** Scale-out once at ~1.013R, stop ratcheted tighter; final DB stop/fill 0.003767 vs last logged 0.00376893 due small new-low tightening below 0.05% event-log threshold. Minor logging granularity only, not a logic bug.

## Epoch record - Active Epoch 001 v9 (descriptive only)

- Window opened 2026-12-30 PST; active card `user_data/desk/epochs/epoch-001.md`; review at n=100 valid closed round trips or 6 weeks.
- Closed sample **n=8** (#74-#81), all v9-origin, all shorts. #72-#73 are v8-origin and excluded; #82 NEAR short opened 17:13:46 UTC is open and excluded.
- Net **+59.10261570 USDC**; gross +66.90715300; fees 7.96470520; funding +0.16016789.
- Win rate **6/8 (75.00%)**; PF_R **1.4215**; avgR **+0.1386R**; max DD_R **2.0114R** (peak cumulative +3.1201R after #77, trough +1.1087R after #81); avg peak-to-exit giveback **0.6902R**; sum R +1.1087R.
- Per-trade netR: #74 +0.8362R, #75 +0.9949R, #76 +0.1305R, #77 +0.5897R, #78 +0.5688R, #79 -1.4596R, #80 +0.6187R, #81 -1.1705R.
- Exit mix: trailing_stop_loss 6, stop_loss 1, desk_max_loss 1.
- **Decision:** Descriptive only under 30 closed trades; no threshold read, no sizing or knob change. Keep v8 funding-aware BE lock and v9 freshness guard intact. No live trading enabled.

## Sources

- `tradesv3.dryrun.sqlite`: trades #80-#81, orders 174-178; #82 open excluded.
- `user_data/desk/journal.jsonl`: #80 cycle 9490e6845d2e rows 1462-1472 + close row 1486; #81 cycle 4b225d27c022 rows 1488-1497 + close row 1522.
- `user_data/desk/stop_events.jsonl`: #80 four rows (initial + 3 trail); #81 one initial row.
- `user_data/logs/desk-bot.log`: entries/fills 07:36-07:48 and 08:06-08:10 PST.
- `user_data/desk/archive_watch.json`: seen includes 80/81, jobs [].
- `user_data/desk/desk_state.json`: day 2027-01-01, day_start_equity 9907.35998069, daily_locked false.
- `user_data/desk/epochs/epoch-001.md`.
- `user_data/data/archive/hyperliquid/1m/PUMP.parquet`: 33129 rows, last bar 17:04 UTC.
- `user_data/strategies/DeskStrategy.py`: managed_stop_price/custom_stoploss/custom_exit/adjust_trade_position; `user_data/strategies/DeskStrategy.py` log_stop_event 5e-4 threshold.
- `.opencode/agents/desk-committee.md`, `.opencode/agents/desk-sentiment.md`; watch notes.
