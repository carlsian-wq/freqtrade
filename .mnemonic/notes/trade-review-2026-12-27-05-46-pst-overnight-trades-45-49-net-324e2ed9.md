---
title: >-
  Trade review 2026-12-27 05:46 PST: overnight trades 45-49 net +16.26 USDC (no
  logic bugs)
tags:
  - freqtrade
  - desk
  - trade-review
  - overnight
  - wld
  - uni
  - dym
  - be-lock
  - trail
lifecycle: permanent
createdAt: '2026-12-27T13:48:09.560Z'
updatedAt: '2026-12-27T13:48:15.407Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-26-15-46-pst-strk-long-44-be-locked-out-a2c737f8
    type: related-to
  - id: trade-review-2026-12-26-11-19-pst-avax-long-42-trailed-out-c-76b0e313
    type: related-to
  - id: trade-review-2026-12-25-21-15-pst-dym-short-38-closed-on-the-794de88e
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-27 05:46 PST: overnight trades 45-49 net +16.26 USDC (no logic bugs)

**Window:** closed 2026-12-27 05:55:47-13:34:27 UTC (2026-12-26 21:55 - 2026-12-27 05:34 PST); entries 03:19:39-12:10:50 UTC. Mode: dry run, Hyperliquid futures, all rules v3, all enters faded fd=1. Sources: tradesv3.dryrun.sqlite (trades + orders), user_data/desk/journal.jsonl, stop_events.jsonl, desk_state.json, archive_watch.json, 1m archives WLD/UNI/DYM + _manifest.json, live Hyperliquid fundingHistory vs cached futures parquet, DeskStrategy.py.

## Headline scorecard

- 5 trades, net **+16.26184363 USDC**, gross +20.425003, fees 4.237666, funding net +0.074507 (credits WLD +0.473632, UNI +0.024770; debit DYM -0.423896).
- 2 wins / 3 losses (40% win rate), profit factor **1.870** (net wins 34.950426 / net losses 18.688583).
- Average net R **-0.015R** (sum -0.0759R over 5): flat in R despite positive USDC.
- Long: 1 trade +15.4135 (+0.623R). Shorts: 4 trades +0.8484 (-0.699R sum).

## Exit-reason table

- Initial stop_loss (46 UNI, 48 UNI): 2 trades, net -18.4633, peak R 0.168 / 0.482, holds 32m10s / 1h10m49s.
- BE lock (47 DYM; DB labels trailing_stop_loss): 1 trade, net -0.2253, peak R 0.583, hold 1h48m04s.
- Trail (45 WLD, 49 UNI; DB trailing_stop_loss): 2 trades, net +34.9504, peak R 0.855 / 2.847, holds 5h40m43s / 1h23m37s.
- No exit_signal, TP, stale, max-hold, signal flip, max-loss or force exit. Trade 49 had one partial scale-out at 1.112R (half) plus final trail exit.

## Per-trade detail

- **45 WLD long** cycle 00316783146b, fd=1, sl 0.02, 5x, entry 03:19:39 @0.25198, exit 09:00:22 @0.25525, order 107 sell market stop 0.25513 avg 0.25525. 1R 24.7525 USDC. Gross +16.0609, fees 1.1211, funding +0.4736 (negative WLD funding: long received), net +15.4135 (+0.623R; gross +0.649R). Peak 0.855R (0.25629), MAE -0.089R. Stop path: initial 0.2469404 -> BE lock 0.25233277 at 07:04:56 (peak 0.526R) -> trail arm 08:31:31 0.25436021 (0.700R) -> 0.25453939 -> 0.25472854 -> 0.25496746 -> 0.2551367 at 08:44:36 (peak 0.855R); monotonic tighter, never loosened. 09:00 1m bar low 0.25503 crossed stop 0.2551367; fill above stop (favorable). Committee agree 0.8 (backtest 105 trades, WR 56.2%, PF 1.303, exp +0.265%, DD 0.28%, Sharpe 4.44; sentiment -0.2). Risk approved margin 247.5178, risk 24.7518, 0 open before, violations [].
- **46 UNI short** cycle 6b49455392e0, fd=1, sl 0.007, 3x, entry 05:23:38 @4.5117, exit 05:55:47 @4.5435, order 102 buy market price 4.5437 avg 4.5435. 1R 5.1984 USDC. Gross -5.2343, fees 0.6707, funding 0, net -5.9050 (-1.136R; gross -1.007R). Peak 0.168R (4.5064), MAE -1.013R (4.5437). Initial stop 4.5432819; 05:55 bar high 4.5436 hit it. No BE/trail (peak <0.5R). Committee agree 0.6 despite backtest 44 trades, WR 38.6%, PF 0.737, exp +0.251%, DD 0.765%, Sharpe -11.59, sentiment -0.3. Risk approved margin 247.5644, risk 5.1989, 1 open (WLD) before, violations [].
- **47 DYM short** cycle 7179b41c12e7, fd=1, sl 0.02, 3x (exchange max 3), entry 07:11:03 @0.00857, exit 08:59:08 @0.00856, order 106 buy market avg 0.00856. 1R 14.8578 USDC. Gross +0.8669, fees 0.6682, funding -0.4239, net -0.2253 (-0.015R; gross +0.058R). Peak 0.583R (0.00847), MAE -0.467R (0.00865). Initial 0.0087414 -> BE lock 0.008558 at 08:50:12 (peak 0.583R), no trail (<0.7R). DB exit_reason trailing_stop_loss but actual event is be_lock (known label quirk). 08:59 bar high 0.00864 crossed 0.008558. Funding: one hourly settlement at 08:00 UTC, live HL DYM rate -0.0005719371 x mark 0.00855 x 86,685.1 = -0.4239 (short pays negative funding); flipped small gross win to small net loss, strategy followed knobs. Cached DYM funding parquet wrongly shows constant +0.000013. Committee agree 0.72 (backtest 110, WR 42.7%, PF 1.104, exp +0.122%, DD 0.37%, Sharpe 1.84; sentiment -0.3). Risk margin 247.6304, risk 14.8578, 1 open, violations [].
- **48 UNI short** cycle 0b606736064f, fd=1, sl 0.015, 3x, entry 07:15:23 @4.5963, exit 08:26:13 @4.6699, order 105 buy market price 4.6678 avg 4.6699. 1R 11.1414 USDC. Gross -11.8938, fees 0.6738, funding +0.0093, net -12.5583 (-1.127R; gross -1.067R). Peak 0.482R (4.5631) <0.5R no BE lock; MAE -1.037R (4.6678). Initial stop 4.6652445; 08:26 bar open 4.6559 high 4.6796 crossed stop; fill 4.6699 is +0.10% / +0.0047 slippage above raw stop inside the 1m pump range (not a gap). Committee agree 0.70 (backtest 139, WR 47.5%, PF 1.071, exp +0.058%, DD 0.24%, Sharpe 1.56; sentiment -0.6). Risk margin 247.6088, risk 11.1424, 2 open before (WLD long, DYM short), violations [].
- **49 UNI short** cycle 94edc7a14123, fd=1, sl 0.01, 5x, entry 12:10:50 @4.6688 amount 264.9 (entry order 108 sell market avg 4.6688). Partial scale-out 13:20:27 order 109 buy 132.4 @4.6189 tag partial_exit (trigger r_now 1.112R >= 1.0 at 13:20:26; only one partial, nr_of_successful_exits blocks repeat). Final exit 13:34:27 order 110 buy 132.5 @4.563 tag trailing_stop_loss. Combined hold 1h23m37s. Combined gross +20.6253 (partial +6.6068, remainder +14.0185), fees 1.1038 (entry 0.5565 + partial 0.2752 + final 0.2721), funding +0.0155 (13:00 settlement on full position, short received UNI +0.0000125 rate), net +19.5370 (+1.580R; gross +1.668R). 1R 12.3677 USDC. Peak 2.847R (4.5359), MAE -0.715R (4.7022). Stop path: initial 4.715488 -> BE lock 4.66226368 at 13:14:31 (peak 0.585R) -> trail 13:15:06 4.6538485 (0.767R) -> ... -> 4.63767605 at 13:20:26 (peak 1.112R) -> monotonic tighter -> 4.55631155 at 13:33:36 (peak 2.847R); post-scale stop always below entry for short (profit-locked), never loosened. Final fill 4.563 is +0.0067 (0.15%) above stop; 13:34 bar open 4.5457 low 4.5415 high 4.5678 rebounded through stop after 13:33 wick low 4.5154 (no gap). Committee agree 0.6 (backtest 187, WR 40.6%, PF 1.095, exp +0.059%, DD 0.31%, Sharpe 2.64; sentiment -0.2). Risk margin 247.4359, risk 12.3718, 0 open before, violations [].

## Counterfactual / forward paths

- 45 WLD: archive through 13:01 UTC (no gap); post-exit range 0.25281-0.25624, close 0.25524 at 13:01 (flat vs exit). BE-only (no trail) never hit 0.25233 and still open ~+0.65R gross at 13:01. Trail 0.25% would exit ~08:51 at ~0.73R gross; 0.75% ~09:04 at ~0.47R; actual 0.45% ~0.65R.
- 46 UNI: after stop UNI rose to 4.565 at 06:15 and 4.737 at 09:25; initial stop protective.
- 47 DYM: archive through 13:00, no gap; after exit fell to 0.00839 at 10:15 then rallied to 0.00937 at 13:00. Initial stop 0.0087414 first crossed 11:09 UTC (high 0.00884), so BE lock saved ~15.7 USDC gross vs -1R initial-stop loss (plus later negative funding).
- 48 UNI: after stop rose to 4.7241 at 08:58 and 4.7371 at 09:25; stop protective.
- 49 UNI: archive ends 13:35 (one post-exit bar close 4.5556); horizon refresh job due 14:05:42 UTC; no gap in manifest. No scale-out counterfactual (all 264.9 held to 4.563): gross 28.0264, fees 1.1005, funding +0.0155, net +26.9414 (+2.18R) vs actual +19.537 (+1.58R), so selling half at 1.11R cost ~7.40 USDC on this runner. Tighter 0.25% trail on peak 4.5359 would give ~1.84R gross combined; wider 0.75% ~1.59R; actual ~1.67R gross. Trail exit 4.563 was slightly better than 13:35 mark 4.5556.

## Anomaly pass

- No logic bugs in trades 45-49. All stop events match DeskStrategy preconditions (BE >=0.5R, trail >=0.7R monotonic, scale-out once at >=1.0R with post-scale stop in profit), fills match 1m bars, execute tags join exactly to DB ids 45-49, all risk approvals violations [], all positions closed, daily lock false, day_start_equity 9900.71027579.
- Trade 47 DB trailing_stop_loss label for a BE-lock exit is the known Freqtrade label quirk; true event be_lock. Funding loss is real live HL funding, not a bug.
- Trade 46 committee agreed on a backtest with PF 0.737 / Sharpe -11.59 (positive +0.251% expectancy, 44 trades, DD 0.76%, sentiment -0.3). Committee followed its written veto criteria (no PF/Sharpe floor); process-quality observation only, not a rule violation. Recommendation only if operator wants: consider PF/Sharpe or MC/WF floor for committee; do not apply now.
- Data caveat: local user_data/data/hyperliquid/futures/{WLD,DYM,UNI}_USDC_USDC-1h-funding_rate.parquet is stale/synthetic (constant 0.000013, wrong sign for WLD/DYM). DB funding_fees match live Hyperliquid fundingHistory x mark x amount (WLD +0.473632, DYM -0.423896, UNI 48 +0.009271); use DB/live funding history for reviews, not cached parquet.
- Pending/normal: trade 49 journal close row absent at 13:46 UTC because close rows are written on next hourly cycle scan (45/47/48 close rows at 09:02:51, 46 at 06:02:45); expect ~14:02 UTC. archive_watch horizon job for trade 49 due 14:05:42 UTC. WLD archive ends 13:01, DYM 13:00, UNI 13:35. One desk-scout JSON parse error at 06:02:55 UTC (cycle c099dec1ce29) did not prevent 6 candidates reviewed and 0 agreed; no trade impact.
- Fees reconciliation: DB fee_open_cost fields look stake/margin-based (e.g. 0.1114 on trade 45) and trade 49 fee_close_cost only covers the partial leg, but close_profit_abs reconciles exactly to 0.045% taker on full fill notionals each leg.

## Epoch record

- Epoch rules v3 (fade skip + full-candle signal flip delay + exchange leverage cap), dry-run, window 2026-12-27 05:55-13:34 UTC: 5 trades, PF 1.870, win rate 40%, average net R -0.015R, net +16.26 USDC. Descriptive only (<30 trades). Decision: no config/strategy/journal/changelog changes, hold knobs as-is (BE cushion unchanged at 0.0005 per operator); report-only review.
