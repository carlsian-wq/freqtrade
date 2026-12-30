---
title: 'Trade review 2026-12-29 DYM long #59: +0.1869 USDC desk_stale, knobs followed'
tags:
  - freqtrade
  - desk
  - trade-review
  - dym
  - desk-stale
  - rules-v6
lifecycle: permanent
createdAt: '2026-12-29T13:45:49.786Z'
updatedAt: '2026-12-30T04:05:57.180Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-28-ltc-long-54-8-997-usdc-desk-stale-kn-815fa0cf
    type: related-to
  - id: trade-review-2026-12-28-strk-long-58-17-408-usdc-stop-out-on-126c4b20
    type: related-to
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: related-to
memoryVersion: 1
---
Trade #59 DYM/USDC:USDC long closed 2026-12-29 08:47:02 UTC (2026-12-29 00:47 PST). Dry run, rules v6, entry cycle 70841fa212f2 (fd=1). Net +0.18686675 USDC (+0.0199R net, +0.0637R gross, +0.0755% margin, +0.0378% notional, +0.0019% day-start equity 9911.5764). First closed rules-v6 trade. Followed the v6 pre-execute guard and stale-exit knobs; no logic bug, no change recommended.

Opened 2026-12-29 07:16:57.829874 UTC (2026-12-28 23:16 PST), held 90.078 min. Cycle 70841fa212f2: refresh at 07:11:52 UTC; technician 07:14:06 UTC wrote DYM short in trend_down (-6.47% 24h), zone [0.00822, 0.00826], stop_distance 0.019, targets [0.00805, 0.00790], confidence 0.60, rationale invalidation 0.0084 swing high, ~2x ATR, last 1h closed high. Fade flipped to long (fd=1), target [0.00843], stop 0.019. Backtest 07:15:12 UTC: DYM long 15m, 127 trades, WR 49.6%, PF 1.374, Sharpe 6.47, expectancy +0.355%, max DD 0.378%, primary DYM 9 trades WR 44.4% exp +1.18% (primary_share 0.0709), walk-forward consistency 0.75 stable, MC 2000 P(profit) 92.45%, P(ruin) 32.05%, verdict robust. Sentiment 0.0 neutral (only currency-conversion headlines). Committee 07:16:56 UTC agree confidence 0.72, leverage 2.0, stop 0.019. Committee size_hint again quoted the 10% aggregate margin cap as single-trade (~$1,980 notional at 2x) vs guard's 2.5% per-slot margin cap $247.50 / ~$495 notional; standing wording mismatch, no order impact. Risk approved margin 247.49710168, risk_amount 9.40488986, equity 9899.88406732, 0 positions open, requested leverage 2.0 <= exchange max 3.0, daily_locked false.

v6 live pre-execute guard (trade_context): mark 0.00824, archive_age_min 6.9 (<=10), entry_zone [0.00822, 0.00826], zone_drift 0.0 (<=0.5%); first target 0.00843 was 1.21R from mark (and 1.08R from fill). Execute at 07:16:57.829 filled 59926.6 DYM at 0.00826 (requested 0.00826, top edge of zone, 0.24% above mark), stake 247.496858, notional 494.993716, 2x, order 130. Entry tag desk:70841fa212f2:sl=0.0190:fd=1. 1R = 0.00015694 price = 9.40488 USDC. Initial stop event 0.00810306 (DB stop_loss 0.00811 rounded to tick); DB initial_stop_loss 0.00785 is the futures guard, tag stop authoritative.

Stored peak max_rate 0.00829 at 07:23 UTC = +0.1912R, never reached 0.5R BE lock (0.0083385) or 0.7R trail (0.0083699), so no BE/trail armed; stop_events has only the initial event, is_stop_loss_trailing=0. Stored MAE min_rate 0.00821 = -0.3186R. Stale exit at 08:47:02.484 UTC (order 131 requested/filled 0.00827, tag desk_stale) because held 90.078 min >=90 and peak 0.191R <0.25R. Exit label desk_stale accurate; close row at 09:02:47 UTC under cycle fa8958f22d46 (rv6) is next-cycle logging. No scale-out, one entry and one exit fill. Peak-to-exit giveback 0.127R (1.1985 USDC).

Gross +0.599266, actual fees 0.445764 (0.222747 open + 0.223017 close, 0.045% notional each leg; DB fee_open_cost 0.1113735861 is the standing margin-based field), funding +0.0333648 credit, net +0.18686675 reconciles. (Stored min_rate 0.00821 used for MAE per skill; the 1m archive's low in the open window is 0.00824, no exit impact.)

Counterfactual: stored peak 0.191R is below BE 0.5R/trail 0.7R, so current trail/lock settings would not have armed; no alternate trail exit under current knobs. Forward path: DYM 1m archive now complete through 2026-12-29 13:14 UTC, archive_watch jobs empty with trade 59 seen. 30m horizon after exit (08:47:02-09:17:02 UTC, 30 bars, no missing bars): high 0.00829 at 09:10, low 0.00822 at 09:15, close 0.00825 at 09:17; no stop/target hit; holding 30 more minutes at 09:17 close would be -0.00002*59926.6 = -1.20 USDC gross vs exit. Later archive: initial stop 0.00810306 first touched at 11:01 UTC (1m low 0.00809), low 0.00807 at 12:15, target 0.00843 never hit through 13:14, last close 0.00818.

Epoch v6 (active): #59 only n=1, long 1/short 0, net +0.1869, gross +0.5993, fees 0.4458, funding +0.0334 credit, PF n/a (1 win, 0 losses), win rate 100%, avg net R +0.0199R, desk_stale 1 net +0.1869 avg peak 0.191R hold 90.1m. Rules v5 closed #51-#58 remains 8 trades, net -17.226, PF 0.658, win rate 50%, avg net R -0.073R; not mixed. Descriptive only (v6 n=1 <<30, v5 n=8); no change.

Anomaly pass: no logic bug in trade #59; all v6 guard, risk, fill, stop and stale-exit conditions met. Benign notes: standing committee size_hint wording mismatch; DB fee_open_cost margin-based field; stored min_rate vs 1m archive low noted above. Memory write is the only write; no config, strategy, journal, state or changelog edits.
