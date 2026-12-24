---
title: >-
  Trade review 2026-12-23 PST: WLD short #16 +0.577R trail-armed clean;
  trade_context metadata bug
tags:
  - freqtrade
  - desk
  - trade-review
  - epoch
  - trailing-stop
  - stop-loss
  - wld
lifecycle: permanent
createdAt: '2026-12-24T03:09:43.422Z'
updatedAt: '2026-12-24T03:09:51.607Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-23-wld-short-1-19r-clean-pump-short-1-4-175d20dd
    type: related-to
  - id: trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
  - id: desk-session-2026-12-19-desk-trades-command-epoch-001-card-p-43da742d
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-23 PST (2026-12-24 UTC) - WLD short #16 (report only)

**Subject:** WLD/USDC:USDC short trade #16, Hyperliquid dry run, dried positive rPNL. Opened 2026-12-24 00:20:16 UTC (2026-12-23 16:20 PST), closed 2026-12-24 02:48:27 UTC (18:48 PST), hold 148.2 min. Enter tag desk:dcdac133a081:sl=0.0160:fd=1. Cycle joins: technician/fade/backtest/sentiment/committee under 035ce356294e, risk/execute under dcdac133a081, scan cycle 1f4966daffb2. Sources: tradesv3.dryrun.sqlite (trades, orders), user_data/desk/journal.jsonl, stop_events.jsonl, desk_state.json, WLD 1m archive, DeskStrategy.py, desk/orchestrator.py, upstream trade_model.py.

## Headline result (trade #16)

- Entry 0.25891 (requested 0.25896; -0.019%); exit 0.25627 (requested 0.25625; +0.008%). Amount 4804.7 (requested 4804.707), stake/margin 248.797 USDC, leverage 5x, notional ~1243.98.
- 1R = open_rate *sl = 0.25891* 0.016 = 0.00414256; risk = 19.9038 USDC (risk decision 19.9076). Realized net +11.49367872 USDC = +0.577R, +4.62% on margin, +0.115% of 9953.82 equity.
- Reconciliation: gross price PnL +12.684408; actual round-trip fees -1.1138784 (open 0.55979319 + close 0.55408521); funding -0.07685087; net +11.49367872.
- Excursions: MFE +0.9366R (min_rate 0.25503), MAE -0.3693R (max_rate 0.26044), giveback 0.359R.
- Decision: technician long 0.60, zone 0.2550-0.2570, stop 1.6%, targets 0.262/0.266; fade flipped to short (fd=1), target 0.25; backtest 136 trades, PF 1.2935, expectancy +0.267%, WR 44.85%, maxDD 0.375%, Sharpe 5.92, not low sample; sentiment -0.3; committee agree 0.73, leverage 5, stop 0.016; risk approved margin 248.845, risk 19.9076, account equity 9953.82, 0 open positions. Executed side/leverage/margin/stop matched the plan; envelope OK.

## Stop path and exit

All stored stops tightened monotonically (lower buy-stop for a short):

- 00:20:16 initial 0.26305256 (entry * 1.016).
- 01:21:16 be_lock peak 0.558R, current 0.2566 -> 0.25867698 (entry * (1 - 0.0009) fee-only; peak >= 0.5R gate met).
- 01:42:36 trail peak 0.717R, current 0.25594 -> 0.25709173 (current * 1.0045; peak >= 0.7R gate met).
- 02:11:25 trail peak 0.758R, current 0.25577 -> 0.25692097.
- 02:24:05 trail peak 0.835R, current 0.25545 -> 0.25659952.
- 02:24:10 trail peak 0.915R, current 0.25512 -> 0.25626804.
- DB final stop 0.25617 = 0.25503 * 1.0045 = 0.2561776 from the 02:30 low; not appended to stop_events (5e-4 relative dedup).
- Exit trailing_stop_loss at 02:48:27, fill 0.25627 = 0.039% above DB stop 0.25617. Close journal synced next cycle at 03:02:34 under cycle 309086dbc3ab. No scale-out (peak 0.937R < 1.0R); no TP/stale/max-hold/max-loss/flip. Dashboard stored trail event exists so Trail armed ON and closed label trailing_stop_loss (not BE lock).

## Anomaly pass

1. **Trade #16 execution and exit followed the knobs; strategy made money.** No trading logic bug. BE and trail armed at the correct peak gates, stops never loosened, exit fill reconciled to the stop plus normal dry-run slippage.
2. **trade_context metadata bug (reporting only, no PnL effect).** Journal trade_context for trade #16 at 00:20:16.882 records top-level side=long (pre-fade) and cycle_id=1f4966daffb2 (scan cycle), while the trade is short and execute/risk cycle is dcdac133a081. Payload technician shows side=short, faded=true. Root: desk/orchestrator.py:1003 calls journal_trade_context(cycle_id, pair, side, ...) with the outer pre-fade side and scan cycle. Same pattern on earlier fade trades (e.g. #7 SUPER: top-level side=short/executed long, cycle 62873e1d626a vs tag 8c8a8d48c330). Recommendation (not applied): pass the execution cycle id and executed side (str(technician.get("side") or side)) or derive both from the returned trade enter_tag.
3. **stop_events dedup hides the final ratchet (observability only).** DeskStrategy.log_stop_event (line 279) suppresses moves under stop_price * 5e-4 relative. Final 0.25626804 -> 0.2561776 (0.038%) was suppressed, so stop_events ends at 0.25626804 while trades.stop_loss is 0.25617. Stop trigger and fill are consistent with the DB stop. Recommendation (not applied): optionally log the final change before exit or lower the dedup threshold; document DB stop as authoritative.
4. **Upstream DB fee_open_cost understates open fee (display issue, PnL correct).** trades.fee_open_cost = 0.11195863893 = margin 248.797 *0.00045, but actual open fee on notional 1243.98 is 0.55979319. fee_close_cost 0.55408521 is notional-based. Upstream freqtrade/persistence/trade_model.py:1310 sets fee_open_cost = fee_open* max_stake_amount (margin for futures). realized_profit uses the correct notional fees and reconciles exactly. Project rule says do not modify upstream; report only. Analyses should use realized_profit or recompute fees from notional.
5. **Historical code version note.** Trade #16 ran on pre-fix DeskStrategy: BE lock used fee-only 0.25867698, not the new 0.14% buffered BE 0.25854753. Trail replaced BE 21 min later and price never returned above 0.25713 after the BE lock, so outcome is unchanged (+11.49 USDC). Bot was restarted 2026-12-23 18:58:57 PST, after fix commit d072bc7ee (18:17 PST) and roster commit e405af93f (18:40 PST), so the restarted process loads the fixes.

## Counterfactuals (stored peak 0.9366R; 0.039% overshoot applied)

- Trail 0.30%: stop 0.255795, fill ~0.255895 -> net +13.30 USDC (+0.668R).
- Trail 0.45% (actual): stop 0.256178/DB 0.25617, fill 0.25627 -> net +11.49 USDC (+0.577R).
- Trail 0.60%: stop 0.256560, fill ~0.25666 -> net +9.62 USDC (+0.483R).
- BE-only old (no trail): exit at 0.258677 plus slippage -> net -0.56 USDC (-0.028R). New BE buffer 0.258548 would follow the same trail path and same +11.49 outcome because the BE level was never revisited.
- Forward path after exit (1m archive now through 2026-12-24 03:02 UTC, 14 min after close): 02:49 0.25652, 02:50 high 0.25715, 02:52 high 0.25737 (+0.43% vs exit fill), 03:02 close 0.25659. A looser 0.60% trail would likely have exited near 0.25666 around 02:50 (~+9.6 USDC). Bars after 03:02 UTC are missing; not reconstructed. Stored min_rate 0.25503 vs archive candle low 0.25490 at 02:30 (mark vs 1m low); stored readings used.

## Epoch record - epoch-001 (descriptive only, n=16 < 30)

Card opened 2026-12-19 PST; review at n=100 valid closed trades or 6 weeks. Window through trade #16 close 2026-12-24 02:48 UTC; valid closed trades #2-#17 n=16 (baseline #2-#3 included; #1 force_exit excluded).

- Headline: net -34.78 USDC; win rate 50.0% (8/16); PF_R 1.238 (USDC PF 0.747); expectancy +0.088R; max drawdown of cumulative R -4.447R; avg peak-to-exit giveback 0.778R; gross -21.02; fees 13.22; funding -0.55.
- Split: SHORT n=13 net +4.81, WR 53.8%, PF_R 1.628, avgR +0.185; LONG n=3 net -39.59, WR 33.3%, PF_R 0.520, avgR -0.334. FADED fd=1 n=11 net -19.06, WR 54.5%, PF_R 1.508, avgR +0.164, maxDD -2.087R. NON-FADED fd=0 n=1 net -19.23, R -1.061. fd unknown (pre-tag) n=4 net +3.51, PF_R 1.509, avgR +0.165.
- Exit table: trailing_stop_loss n=11 net +100.76, sumR +7.144, avg peakR 1.167, avg hold 193.5 min; stop_loss n=5 net -135.55, sumR -5.736, avg peakR 0.205, avg hold 367.2 min. The trailing_stop_loss bucket includes 3 BE-lock-only trades (#5, #12, #17); all 8 trades with a stored trail event (#2, #3, #9, #10, #11, #13, #14, #16) were positive.
- Fixed decision rules: PF >= 1.2 met (1.238), expectancy > +0.1R not met (+0.088R). Not at review threshold; descriptive only; no knob decision. Note: the BE-buffer fix and roster change now live are lock-setting/roster changes under the epoch card reset rule; operator should decide whether to open a new epoch card (report only; no files edited).

## Context

WLD short #14 (faded 3x) closed earlier the same PST day, +24.05 USDC / +1.190R, trail-armed with half scale-out at 1.05R; clean reference trade. Trade #16 is a second clean WLD fade-short win, smaller R because it never reached 1R scale-out and gave back 0.359R from peak.
