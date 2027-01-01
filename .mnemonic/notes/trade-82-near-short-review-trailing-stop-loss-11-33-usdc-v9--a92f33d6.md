---
title: >-
  Trade #82 NEAR short review - trailing_stop_loss +11.33 USDC, v9 n=9 -
  2027-01-01
tags:
  - freqtrade
  - desk
  - trade-review
  - near
  - rules-v9
  - epoch-001
  - trailing-stop
  - committee
lifecycle: permanent
createdAt: '2027-01-01T19:20:13.444Z'
updatedAt: '2027-01-01T19:32:25.844Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trades-80-81-pump-short-review-trailing-stop-loss-stop-loss--337e4f0e
    type: related-to
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: standing-watch-desk-max-loss-exit-priority-and-committee-evi-6e96cb88
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502
    type: related-to
memoryVersion: 1
---
# Trade #82 NEAR short review - trailing_stop_loss +11.33 USDC, v9 n=9 (report only)

**Reviewed:** 2027-01-01 (report only; no config, strategy, journal, state, or changelog edits; no bot restart)
**Window:** 2027-01-01 17:13:46-19:14:57 UTC (09:13-11:14 PST), dry run
**Bottom line:** #82 NEAR short won **+11.33332885 USDC (+0.7264R)** on a trailing-stop exit. Entry, v9 freshness guard, risk sizing, v8 funding-aware BE lock and trail all followed knobs. Active v9 Epoch 001 is now **n=9: net +70.43594 USDC, PF_R 1.6977, win rate 7/9 (77.78%), avgR +0.2039R, maxDD_R 2.0114R**. Watch hits: #82 repeats the forbidden committee walk-forward wording upgrade ("mixed not fragile", now 5th recurrence); #82 size_hint arithmetic is correct but still quotes the full 10% margin cap vs risk guard per-slot sizing; #82 stop overshoot is small 0.0246% / 0.1798 USDC / 0.0115R; no desk_max_loss exit. No knob or sizing change.

## Window scorecard (#82 only)

- Trade #82, NEAR/USDC:USDC short, cycle 9673f5341afa, tag desk:9673f5341afa:sl=0.0210:fd=1, v9 rules, faded technician long.
- Count 1; net **+11.33332885 USDC**; gross +11.97817000; fees 0.66326307; funding **+0.01842192 USDC credit** (positive = received).
- Win rate 1/1 (100%); PF_R n/a (no losses); avgR +0.726406545R; sumR +0.726406545R; giveback 0.262692R.
- Long/short: 0/1 short. Hold 121.1877m (2h01m11s). Exit reason trailing_stop_loss, count 1, peak 0.9891R.
- Peak 0.989099R; MAE 0.542862R; entry 2.7105 (requested 2.7104), exit 2.6668 (requested 2.6669), 3x, actual stake 247.64935 USDC, entry notional 742.94805, 1R = 15.60190905 USDC.

## Trade #82 detail and entry/v9 checks

- Orders 179 entry sell 274.1 NEAR @2.7105 cost 742.94805 (requested 274.198 due 0.1 precision); 181 exit buy 274.1 @2.6668 cost 730.96988 (requested 2.6669); no scale-out.
- Full entry fee 0.33432662 + exit fee 0.32893645 = 0.66326307; DB fee_open_cost (0.11144) is stake-based and under-reports; close_profit_abs reconciles gross 11.97817 - fees 0.66326307 + funding credit 0.01842192 = 11.33332885.
- Technician long NEAR zone [2.69,2.715], stop 0.021, targets 2.76/2.82, conf 0.65, faded to short target 2.645. Backtest 68 trades, WR 50%, PF 1.1701, Sharpe 1.7134, expectancy +0.001866, maxDD 0.456%; MC P(profit) 67.9% (borderline); WF 4 windows consistency 0.5, avg 0.001866, verdict **mixed**; primary NEAR 17 trades, WR 41.2%, expectancy -0.003574 (negative caveat noted by committee). Sentiment 0.0 neutral. Committee agree 0.6. Risk approved 3x, margin 247.72879761, risk_amount 15.60691425, violations []; exchange max 10x, 0 open positions, daily unlocked.
- v9 entry guard: refresh 17:10:01 (last bar 17:09), second pre-execute refresh 17:13:45 (last bar 17:12), execute 17:13:46.620. trade_context mark 2.715, archive_age_min 0.8 (<2), entry_zone [2.69,2.715], zone_drift 0.0, fill open_rate 2.7105 inside zone beside live mark. Clean v9 entry; fill ~0.166% below mark but inside zone.
- Stop path (10 stop_events rows): initial 2.7674205 at 17:13:46 (2.7105*1.021); MAE -0.543R (max_rate 2.7414). BE lock armed 18:53:46 at peak 0.522R, stop 2.7039948 = entry - 0.24% (0.09% fee + 0.15% cushion); funding +0.00926801 was a rebate, ignored per v8 (positive = received; no funding cost added, no loosening). Trail armed 19:00:01 peak 0.71R stop 2.68211545; then ratcheted down non-looser through 19:11:16 peak 0.989R at 2.6542, final stop **2.6661439** = 2.6542 + max(0.0045*2.6542=0.0119439, 1*ATR 0.01125714). DB stop_loss 2.6661 is 4-dp rounding.
- Peak 0.989R stayed just below 1.0R scale-out threshold, so no half scale-out was correct. Trail held; stop crossed in 19:14 bar (high 2.6665 > 2.6661439), exit detected 19:14:56.330, trailing_stop_loss filled 19:14:57.611 at 2.6668. No stop loosening, no desk_max_loss (r_now positive +0.768R at fill).

## Standing watches

### Stop-market fill overshoot

- #82 nominal last logged stop **2.6661439** -> requested 2.6669 -> fill **2.6668**: overshoot **0.02461% / 0.1798 USDC / 0.01153R** (trail exit). Requested-to-fill was favorable (-0.00375% / -0.0274 USDC / -0.00176R); no extra requested-vs-fill slippage. Against DB rounded stop 2.6661: 0.0263% / 0.1919 USDC / 0.0123R.
- Last 10 stop-like exits #73-#82: 7/10 positive overshoot; avg positive ~0.0987%, max 0.455% (#79 desk_max_loss). Excluding #79 outlier: 6/9 positive, avg ~0.0393%, max 0.086% (#73). #82 is small and in line with normal trail overshoot; no clustering; no config change.

### desk_max_loss exit-priority watch

- No desk_max_loss in #82. Exit was trailing_stop_loss at positive R; max-loss threshold (-1.2R) never approached. No new preemption/mislabel occurrence.

### Committee evidence watch

- #82 sentiment 0.0 correctly cited as neutral, no sign inversion. MC 67.9%, PF 1.17, Sharpe 1.71, expectancy +0.0019, max DD 0.46%, primary NEAR -0.0036/41%/17 trades all match stored backtest output.
- **WF wording recurrence:** stored verdict **mixed**; committee wrote "walk-forward 'mixed' not fragile" — explicitly forbidden upgrade. This is the 5th recurrence (#75, #76, #79, #81, #82). No decision/execution impact (mixed passes the gate; only fragile vetoes), but frequency is growing; recommend (do not apply) stricter committee prompt/validation for exact verdict wording.
- **size_hint:** #82 says "Risk about 0.6% of equity (~$62) at 3x using ~$990 margin (10% cap), under both the 2.5% risk and 10% total-margin limits." Arithmetic is internally consistent: ~990 is ~10% of 9909.15 equity, 3x notional ~2970, 2.1% stop risk ~62 (~0.63% equity). This is not the #81 arithmetic error (correctly identifies ~$990, not $9.7k, as the 10% cap), but it still proposes full 10% cap margin vs risk guard's per-slot 2.5% margin allocation (247.73 margin / 15.61 risk, 4x smaller), same pattern as #80. Risk guard ignored size_hint and sized independently; no execution/sizing impact.

## Counterfactual and forward path

- Exact-stop counterfactual at nominal 2.6661439: net ~+11.51325 USDC (+0.7379R) vs actual +11.33333 (+0.7264R); overshoot cost ~0.1799 USDC / 0.01153R.
- Mechanical half-trail-distance reprice from stored 0.989R peak (distance 0.00597195) would imply stop ~2.66017 and ~+13.15 USDC (+0.843R) if filled there; this is a peak reprice, not a path simulation, one trade, not a tuning signal.
- Post-exit archive coverage incomplete at review: archive refreshed through last bar 19:16 UTC; only 2 post-close bars (19:15-19:16) of 30m window 19:15-19:44 (2/30) and 60m window 19:15-20:14 (2/60). So far low 2.6668 (0 favorable), high 2.6716 (~0.0843R adverse), last 2.6710 (~0.0738R adverse vs exit 2.6668). archive_watch seen includes 82; close refresh job ran (horizon job due 19:46:12 UTC pending). Missing tail is pending, not a trade bug.

## Anomaly pass

1. **#82 committee WF wording upgrade — agent reasoning/contract issue, no trade/sizing impact.** "mixed not fragile" repeat #5; recommend prompt/validation tightening, report-only. Size_hint arithmetic correct but cap-vs-slot divergence continues, no impact.
2. **#82 stop overshoot — execution slippage, not a logic bug.** 0.0246% / 0.1798 USDC / 0.0115R; small, in line with normal trail fills; keep watch.
3. **#82 peak just under 1R scale-out — strategy followed knobs.** Peak 0.989R <1.0R, so no scale-out; BE lock and trail ratcheted correctly, no stop loosened, funding rebate ignored correctly; trailing_stop_loss label matches rules/stop_events.
4. **Journal close row not yet emitted at review time** (expected next hourly cycle; DB row + log exit_fill present), not a bug.

## Epoch record - Active Epoch 001 v9 (descriptive only)

- Window opened 2026-12-30 PST; active card user_data/desk/epochs/epoch-001.md; review at n=100 valid closed round trips or 6 weeks.
- Closed sample **n=9** (#74-#82), all v9-origin, all shorts. #72-#73 v8-origin excluded; #83 PUMP short opened 18:12:55 UTC is open and excluded.
- Net **+70.43594455 USDC**; gross +78.88532301; fees 8.62796827; funding +0.17858981.
- Win rate **7/9 (77.78%)**; PF_R **1.697742**; avgR **+0.203899R**; maxDD_R **2.011387R** (peak cumulative +3.120073R after #77, trough +1.108686R after #81; #82 recovered to +1.835093R); avg peak-to-exit giveback **0.642743R**; sumR +1.83509262R.
- Per-trade netR: #74 +0.8362R, #75 +0.9949R, #76 +0.1305R, #77 +0.5897R, #78 +0.5688R, #79 -1.4596R, #80 +0.6187R, #81 -1.1705R, #82 +0.7264R.
- Exit mix: trailing_stop_loss 7, stop_loss 1, desk_max_loss 1.
- **Decision:** Descriptive only under 30 closed trades; no threshold read, no sizing or knob change. Keep v8 funding-aware BE lock and v9 freshness guard intact. No live trading enabled.

## Sources

- tradesv3.dryrun.sqlite: trade #82, orders 179/181; #83 open excluded.
- user_data/desk/journal.jsonl: cycle 9673f5341afa rows 1544-1554; close row pending next hourly cycle.
- user_data/desk/stop_events.jsonl: 10 rows for #82 (initial + be_lock + 8 trail).
- user_data/logs/desk-bot.log: entry 09:13 PST, exit 11:14 PST.
- user_data/data/archive/hyperliquid/1m/NEAR.parquet: last bar 19:16 UTC; 2 post-close bars.
- user_data/desk/archive_watch.json: seen includes 82; horizon job due 19:46:12 UTC.
- user_data/desk/desk_state.json: day 2027-01-01, day_start_equity 9907.35998069, daily_locked false.
- user_data/desk/epochs/epoch-001.md, user_data/strategies/DeskStrategy.py, desk/risk.py, .opencode/agents/desk-committee.md, .opencode/agents/desk-sentiment.md, watch notes.
