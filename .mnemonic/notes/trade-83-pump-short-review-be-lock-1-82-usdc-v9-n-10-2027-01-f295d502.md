---
title: 'Trade #83 PUMP short review - BE lock +1.82 USDC, v9 n=10 - 2027-01-01'
tags:
  - freqtrade
  - desk
  - trade-review
  - pump
  - rules-v9
  - epoch-001
  - be-lock
  - committee
lifecycle: permanent
createdAt: '2027-01-01T19:32:25.232Z'
updatedAt: '2027-01-01T22:25:33.586Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-82-near-short-review-trailing-stop-loss-11-33-usdc-v9--a92f33d6
    type: related-to
  - id: trades-80-81-pump-short-review-trailing-stop-loss-stop-loss--337e4f0e
    type: related-to
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: standing-watch-desk-max-loss-exit-priority-and-committee-evi-6e96cb88
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: desk-session-2027-01-01-desk-trade-analysis-skill-always-end-587e73c2
    type: related-to
memoryVersion: 1
---
# Trade #83 PUMP short review - BE lock +1.82 USDC, v9 n=10 (report only)

**Reviewed:** 2027-01-01 (report only; no config, strategy, journal, state, or changelog edits; no bot restart)
**Window:** 2027-01-01 18:12:55-19:25:07 UTC (10:12:55-11:25:07 PST), dry run
**Bottom line:** #83 PUMP/USDC:USDC short won **+1.81817870 USDC (+0.0563R)** on a BE-lock exit (engine label trailing_stop_loss). Entry, v9 freshness guard, risk sizing, v8 funding-aware BE lock and stop behavior followed knobs. Active v9 Epoch 001 is now **n=10: net +72.25412 USDC, PF_R 1.7191, win rate 8/10 (80.0%), avgR +0.1891R, maxDD_R 2.0114R**. Standing watches: stop overshoot tiny (+0.00446% nominal, 0.0551 USDC, 0.0017R); no desk_max_loss; no committee sentiment sign or WF wording error (WF stored verdict stable quoted exactly); size_hint arithmetic correct and counts existing margin; entry fill was 0.183% below live mark / 0.209% below zone low (market slippage, fresh snapshot). No knob or sizing change.

## Window scorecard (#83 only)

- Trade #83, PUMP/USDC:USDC short, cycle 956e5fe4fc19, tag desk:956e5fe4fc19:sl=0.0261:fd=1, v9 rules, faded technician long.
- Count 1; net **+1.81817870 USDC**; gross +2.91611700; fees 1.11322766475; funding **+0.01528936344 USDC credit** (positive = received).
- Win rate 1/1 (100%); PF_R n/a (no losses); avgR +0.056252644R; sumR +0.056252644R; giveback 0.565275071R.
- Long/short: 0/1 short. Hold 72.2054m (1h12m12s). Exit reason trailing_stop_loss, count 1, peak 0.621527715R.
- Peak 0.621527715R; MAE 0.270665295R; entry 0.003822 (requested 0.003823), exit 0.003813 (requested 0.003812), 5x, stake 247.6755372 USDC, entry notional 1238.377686, 1R = 32.3216576046 USDC.

## Trade #83 detail and entry/v9 checks

- Orders 180 entry sell market 324013 PUMP @0.003822 cost 1238.377686 (requested 0.003823); 182 exit buy market 324013 @0.003813 cost 1235.461569 (requested 0.003812); no scale-out.
- Full entry fee 0.5572699587 + exit fee 0.55595770605 = 1.11322766475; DB fee_open_cost (0.11145399174) is stake-based and under-reports; close_profit_abs reconciles gross 2.91611700 - fees 1.11322766475 + funding credit 0.01528936344 = 1.81817870.
- Decision: technician long PUMP conf 0.55 zone [0.003830, 0.003840], stop 0.0261, target 0.003969; fade flipped to short target 0.003701. Backtest 69 trades, WR 49.3%, PF 1.28196, expectancy +0.003654 (+0.37%), Sharpe 2.9065, maxDD 0.3136%; MC P(profit) 79.25% / prob_ruin 39.2% / verdict borderline; WF 4 windows consistency 0.75, avg 0.003572, verdict stable; primary PUMP 3 trades, WR 66.7%, expectancy +0.007859 (+0.79%), primary share 4.35% (small, do not flag). Sentiment -0.3 supports short. Committee agree 0.72, leverage 5.0, stop 0.0261. Risk approved 5x, margin 247.74078948, risk_amount 32.33017303, violations [], exchange max 10x; account had 1 open short (#82) at decision, 2 positions after entry and 2 shorts <= caps, daily unlocked.
- v9 entry guard: review snapshot mark 0.003836 age 0.9 inside zone drift 0.0; pre-execute refresh 18:12:54 got last bar 18:11, mark 0.003829, archive_age_min 0.9 (<2), zone_drift 0.000261 (0.0261% below zone low, tolerance 0.5%), execute 18:12:55. Entry fill 0.003822 was 0.183% below pre-execute mark (0.0702R / ~2.268 USDC gross adverse to a short) and 0.209% below zone low; fresh snapshot and mark near zone, so this is market-order slippage, not a stale-snapshot UNI #68 pattern (compare #80 fill -0.395% vs mark). Guard valid.
- Stop path (2 stop_events rows): initial 0.00392175 at 18:12:55; BE lock 19:00:12.105 at peak 0.501R/current 0.003772, stop 0.00381283 = entry * (1 - 0.0024) (0.09% fee + 0.15% cushion), funding 0.0. Later peak 0.621527715R at min_rate 0.003760 (<0.7R trail arm threshold 0.00375217), so no trail event; stop only tightened and never loosened. Positive final funding +0.015289 credit was ignored per v8 (no loosening). DB stop_loss 0.003812 is price_to_precision round-down; nominal event stop 0.00381283.
- Exit: 19:25 bar high 0.003814 crossed 0.00381283; detected 19:25:06.248, order 19:25:07.334, filled 19:25:07.579 at 0.003813; r_now positive ~+0.090R gross, MAE max -0.2707R, so no desk_max_loss. Exit label trailing_stop_loss is Freqtrade generic custom-stop label (is_stop_loss_trailing=1) though actual event is be_lock only (same known quirk as #76, dashboard reads stop_events). No scale-out (peak <1.0R), no TP, no stale/max-hold/signal flip (fd=1). BE-lock exit net positive after fees and funding. Journal close row not yet emitted (close rows for #82/#83 pending next sync cycle); DB and log close present.

## Standing watches

### Stop-market fill overshoot

- Nominal last logged stop 0.00381283 -> fill 0.003813: overshoot **0.00446% / 0.05508 USDC / 0.001704R** (BE-lock exit). Requested 0.003812 -> fill 0.003813: +0.02623% / 0.324013 USDC / 0.010025R (requested price is rounded-down stop).
- Last 11 stop/trail exits #73-#83: 8/11 positive nominal overshoot, avg positive 0.0869%, max +0.4553% (#79 desk_max_loss). Excluding #79: 7/10 positive, avg positive 0.0343%, max +0.0860% (#73). #83 tiny and in line; no clustering.

### desk_max_loss exit-priority watch

- No desk_max_loss in #83; worst MAE -0.2707R, peak +0.6215R, exit positive +0.0563R. No preemption or stop-through mislabel recurrence. Baseline remains #67 and #79 only.

### Committee evidence watch

- Sentiment -0.3 correctly cited as supporting short; no sign inversion. WF stored verdict stable quoted exactly as walk-forward stable; no forbidden upgrade (WF wording recurrences remain #75, #76, #79, #81, #82 = 5; #83 clean). Top-level metrics 69/PF 1.28/expectancy +0.37%/Sharpe 2.91/maxDD 0.31% and primary +0.79% match stored output. MC cited P(profit) 79.2% >= 60% correctly; stored MC verdict borderline/prob_ruin 39.2% not cited but gate is Pprofit-based and WF not fragile, so no gate misstatement.
- size_hint: Risk ~97 USDC (~1.0% of 9909.63 equity) at 5x, ~3717 USDC notional, total margin hits 10% cap with existing 247.65 position. Arithmetic is internally consistent: existing margin 247.65 + headroom 743.31 = 990.96 = 10% cap; 743.31*5=3716.57 notional;*2.61%=97.00 risk (0.98% equity). Unlike #80/#82 it correctly nets the existing open position; unlike #81 no arithmetic error. It still differs from risk guard per-slot cap 247.74 margin / 32.33 risk (risk.py caps per position at 10%/4); advisory only, guard sized independently, no sizing/execution impact.

## Counterfactual and forward path

- Exact nominal BE stop 0.00381283: net +1.87326091 USDC (+0.05795683R) vs actual +1.81817870 (+0.05625264R); overshoot cost 0.05508 USDC / 0.001704R.
- Lock cushion reprice from entry: fee-only 0.09% lock 0.0038185602 -> net ~+0.0166 USDC (+0.0005R); old v6 0.14% total (0.09% fee + 0.05% cushion) lock 0.0038166492 -> net ~+0.6358 USDC (+0.0197R); current v7/v8 0.24% total -> +1.8742 USDC (+0.0580R). At stored peak price 0.003760, gross would be 0.6215R; net if exited at peak ~+18.9909 USDC (+0.5876R), so giveback to actual exit 0.5653R. A hypothetical trail armed at the stored peak with current ATR distance 0.0000222857 gives stop 0.0037822857, net ~11.7700 USDC (+0.3642R) if filled there; stored-peak reprice only, not a path simulation or tuning signal.
- Post-exit archive incomplete at review: close 19:25:07 UTC; PUMP archive refreshed through last bar 19:26 UTC, only 1 completed post-close bar (19:26 O0.003807 H0.003807 L0.003803 C0.003806). 30m window 19:26-19:55 has 1/30 bars (29 missing); 60m 19:26-20:25 has 1/60 (59 missing). So far price fell after exit (favorable to closed short): low 0.003803 = +0.1002R, last 0.003806 = +0.0702R, high 0.003807 = +0.0601R, no adverse move vs exit 0.003813. archive_watch seen includes 83; close refresh ran; horizon job due 2027-01-01T19:56:22.579Z pending (#82 horizon due 19:46:12Z). Missing tail pending refresh, not a trade bug.

## Anomaly pass

1. **Entry fill outside zone / below live mark - execution slippage, not logic bug.** Fill 0.003822 vs pre-execute mark 0.003829 (0.183% / 0.070R adverse for short, ~2.268 USDC gross) and zone low 0.003830 (0.209% below). Snapshot age 0.9m, mark drift 0.0261% < 0.5% tolerance, no stale snapshot; recent PUMP #80 had -0.395% fill vs mark. No rule change recommended; note as entry slippage.
2. **Exit label trailing_stop_loss on be_lock-only trade - known Freqtrade generic label, no strategy bug.** stop_events has initial + be_lock only; peak 0.6215R < 0.7R trail arm; stop tightened only; fill crossed the 19:25 bar high. Exit net positive, v8 funding rebate ignored. Strategy followed knobs.
3. **Committee evidence - no new error.** WF verdict stable quoted exactly; sentiment sign correct; size_hint arithmetic correct and accounts existing position; MC borderline omission noted but gate check accurate; no veto/sizing impact.
4. **Journal close row missing at review time** - expected next sync cycle; DB trade/order rows and logs have close; not a bug.

## Epoch record - Active Epoch 001 v9 (descriptive only)

- Window opened 2026-12-30 PST; active card user_data/desk/epochs/epoch-001.md; review at n=100 valid closed round trips or 6 weeks.
- Closed sample **n=10** (#74-#83), all v9-origin, all shorts. #72-#73 v8-origin excluded; no open trades at review (max id 83, all closed).
- Net **+72.25412325 USDC**; gross +81.80144001; fees 9.74119593; funding +0.19387918 (net credit).
- Win rate **8/10 (80.0%)**; PF_R **1.71913093**; avgR **+0.189134526R**; sumR +1.891345262R; maxDD_R **2.011387096R** (peak cumulative +3.120073169R after #77, trough +1.108686073R after #81; #83 cumulative +1.891345262R); avg peak-to-exit giveback **0.634996657R**.
- Per-trade netR: #74 +0.8362R, #75 +0.9949R, #76 +0.1305R, #77 +0.5897R, #78 +0.5688R, #79 -1.4596R, #80 +0.6187R, #81 -1.1705R, #82 +0.7264R, #83 +0.0563R.
- Exit mix: trailing_stop_loss 8, stop_loss 1, desk_max_loss 1. Note trailing_stop_loss includes BE-lock-only exits #76 and #83 (no trail event); true trail exits #74,#75,#77,#78,#80,#82 = 6.
- **Decision:** Descriptive only under 30 closed trades; no threshold read, no sizing or knob change. Keep v8 funding-aware BE lock and v9 freshness guard intact. No live trading enabled.

## Sources

- tradesv3.dryrun.sqlite: trade #83, orders 180/182; #74-#83 epoch; max id 83 all closed.
- user_data/desk/journal.jsonl: cycle 956e5fe4fc19 rows 1572-1583; close row for #83 (and #82) pending next sync; latest journal line 1640 at 19:18:59 UTC.
- user_data/desk/stop_events.jsonl: 2 rows for #83 (initial, be_lock).
- user_data/logs/desk-bot.log: entry 10:12:55 PST, exit detected 11:25:06, fill 11:25:07 PST.
- user_data/data/archive/hyperliquid/1m/PUMP.parquet: last bar 19:26 UTC, 1 post-close bar.
- user_data/desk/archive_watch.json: seen includes 83; horizon job due 19:56:22 UTC.
- user_data/desk/desk_state.json: day 2027-01-01, day_start_equity 9907.35998069, daily_locked false.
- user_data/desk/epochs/epoch-001.md, user_data/strategies/DeskStrategy.py, desk/risk.py, desk/orchestrator.py, desk/market.py, freqtrade/strategy/interface.py, freqtrade/persistence/trade_model.py, .opencode/agents/desk-committee.md, .opencode/agents/desk-sentiment.md, watch notes.
