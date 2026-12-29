---
title: 'Trade review 2026-12-28 LTC long #57: +5.715 USDC trail exit, knobs followed'
tags:
  - freqtrade
  - desk
  - trade-review
  - ltc
  - trailing-stop
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-29T04:22:27.083Z'
updatedAt: '2026-12-29T04:22:31.993Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-28-strk-long-58-17-408-usdc-stop-out-on-126c4b20
    type: related-to
  - id: trade-review-2026-12-28-ltc-long-54-8-997-usdc-desk-stale-kn-815fa0cf
    type: related-to
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
memoryVersion: 1
---
Trade #57 LTC/USDC:USDC long closed 2026-12-29 04:02:07 UTC (2026-12-28 20:02 PST). Dry run, rules v5 decision, cycle e615a82538e5 (parent f7eec5d46ff2), fd=1. Net +5.715 USDC (+2.31% margin, +0.46% notional, +0.058% equity, +0.419R). Followed the v5 entry guard and stop-management knobs; no logic bug, no change recommended.

Opened 00:14:34 UTC (2026-12-28 16:14 PST), held 227.6 min (3h48m). Technician wrote a short in trend_down (LTC -5.17% 24h), faded to long, zone [39.45, 39.80], stop 0.011, target 39.12 mirrored to 40.13, confidence 0.60. After-technician v5 guard at ~00:12 UTC: mark 39.614 (00:09 bar), archive age 3.2 min, zone drift 0, stop ATR check passed, first target 1.16R from zone mid 39.625 and 1.18R from mark. Backtest 197 trades, WR 48.7%, PF 1.354, Sharpe 9.17, exp +0.213%, max DD 0.228%, MC P(profit) 0.958 and P(ruin) 0.1225, walk-forward stable 4/4; primary LTC 45 trades WR 66.7% exp +0.284% (primary_share 0.2284). Sentiment -0.2. Committee agree 0.78, leverage 5.0, stop 0.011. Risk approved margin 247.789 (2.5% equity per-slot), risk_amount 13.628 (0.1375% equity), 5x <= desk 5 / exchange 10, 0 positions open. Committee size_hint again quoted ~$991 margin / ~$4.96k notional / ~0.55% equity risk vs the guard's 247.79 / 13.63; standing prompt mismatch, no order impact.

Execute at 00:14:34 filled 31.2 LTC @ 39.701 inside zone [39.45, 39.80], +0.22% vs recorded mark 39.614; snapshot age at fill 5.6 min from the 00:09 bar (<10 min), zone drift 0. v5 had no live pre-execute reread, but the fill was in zone and fresh, so no #58-style gap. The mirrored target 40.13 from the actual fill 39.701 was only 0.982R; v5 checked from zone mid (1.16R), and a v6 live-mark pre-execute check near 39.70 would sit at the 1R boundary (mark above 39.6934 gives target_too_close). Entry tag desk:e615a82538e5:sl=0.0110:fd=1.

1R = 0.436711 price = 13.625 USDC. Initial stop 39.264289. Stored MAE min_rate 39.541 = -0.366R. Stored peak max_rate 40.108 (03:44 UTC 1m high 40.110) = +0.932R, never reached 1R price 40.1377 so no 1R scale-out. Stale check at 90 min (01:44:34 UTC): 1m archive high to then 39.905 at 01:11 = +0.467R >= 0.25R stale gate, so stale correctly did not fire. BE lock at 02:34:11 UTC peak 0.552R, stop 39.7565814 (entry * 1.0014). Trail armed 03:40:51 UTC peak 0.726R, stop 39.837919, then ratcheted monotonically: 39.869775 (0.799R), 39.891676 (0.850R), 39.917559 (0.909R). Final max_rate 40.108 gives 39.927514 -> DB stop_loss 39.928; that last 0.009955 step was not logged in stop_events because it is below the strategy's 0.05% stop-change log filter (~0.01996), not a loosened stop. 04:02 UTC candle low 39.927 took the stop; exit order 04:02:07 requested 39.923, filled avg 39.922 (0.015% below stop, normal stop-market slippage). Exit label trailing_stop_loss accurate with trail events present and is_stop_loss_trailing=1. Peak-to-exit giveback 0.426R (5.80 USDC).

Gross +6.895, actual fees 1.118 (0.045% both legs; DB fee_open_cost 0.111 is the standing margin-based field), funding -0.0621 paid, net +5.715 reconciles. One entry fill and one exit fill, no scale-out.

Counterfactual trail reprice from stored peak 40.108: 0.30% stop 39.988 would exit in the 04:02 bar around +0.57R net (~+7.77 USDC at the stop); ATR 1.0x (ATR 0.0681) stop 40.040 is tighter than the 0.45% trail and would exit around +0.69R net (~+9.40 USDC); 0.60% stop 39.867 and 0.70% stop 39.827 were not touched by the last archived bar 04:03 UTC. Actual 0.45% stop 39.9275 lost by 0.0005 to the 04:02 low 39.927. Forward 1m archive currently ends at 04:03 UTC (04:03 O 39.964 H 39.965 L 39.964 C 39.965, +0.11% vs exit); the 30-min horizon job is due 04:33:22 UTC and has not run as of 04:20 UTC, so later bars are pending, not a gap.

Epoch v5 closed #51-#58 (8 trades, all long fd=1): net -17.226 USDC, gross -9.088, fees 8.020, funding -0.1179, PF 0.658, win rate 50.0%, avg weighted R -0.117R. Exit split: desk_stale 2 net -20.968 avg peak 0.142R 90.1m; stop_loss 2 net -29.403 avg peak 0.095R 37.6m; trailing_stop_loss 4 net +33.146 avg peak 0.851R 148.2m. Descriptive only (n=8). Journal rotated to v6 at 02:36 UTC while #57 was open; its close row is rv6 under cycle 18b72af358f3, but the entry decision is v5. v6 has 0 closed trades; the new live pre-execute guard was not active for #57's entry.
