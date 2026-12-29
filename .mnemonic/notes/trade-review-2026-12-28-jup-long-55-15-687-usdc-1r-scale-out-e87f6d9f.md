---
title: >-
  Trade review 2026-12-28 JUP long #55: +15.687 USDC, 1R scale-out then trail,
  followed knobs
tags:
  - freqtrade
  - desk
  - trade-review
  - jup
  - scale-out
  - trailing-stop
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-29T00:08:26.554Z'
updatedAt: '2026-12-29T00:08:26.554Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
Trade #55 JUP/USDC:USDC long closed 2026-12-28 21:25:42 UTC (13:25 PST). Dry run, rules v5, cycle 68fbdf9225fb, fd=1. Net +15.687 USDC (+6.33% on margin). Followed the v5 knobs; no logic bug.

Opened 17:22:09 UTC (09:22 PST), held 243.6 min. Technician wrote a short in trend_down (JUP -5.54% 24h), faded to long, zone [0.1860, 0.1872], stop 0.016, target 0.1897, confidence 0.62. Entry guard: mark 0.18618, archive age 3.6 min, zone drift 0; fill 0.18642 inside the zone, 6642 units, margin 247.61 at 5x (exchange max 10), risk 19.81 USDC. 1R = 0.00298272 (price 0.189403). Backtest 112 trades, WR 46.4%, PF 1.18, Sharpe 2.84, exp +0.157%, MC P(profit) 71.9% borderline, WF consistency 0.75 stable (window 2 negative); primary JUP 21 trades exp -0.155%. Sentiment -0.5 (JUP staking reward cut news). Committee agree 0.55, flagged thin/negative primary and mildly negative sentiment; size_hint quoted ~$743 margin / ~$59 risk (full remaining 10% book) while the guard approved the 4-slot cap 247.61 / 19.81 (same prompt-vs-guard mismatch as #54, no order impact).

Path: stored MAE -0.355R (0.18536). BE lock at 21:00:41 UTC peak 0.52R, stop 0.18668099. Trail armed 21:15:56 UTC peak 0.724R, stop 0.18773139, then ratcheted monotonically through 0.18862734 at 21:21:16 UTC peak 1.026R (max_rate 0.18948). Scale-out fired 21:21:07 UTC: 3321 sold at 0.18942 (1.006R, first touch of 1R). Remainder 3321 exited 21:25:42 UTC at 0.18850, requested 0.18855, 0.067% below the 0.18863 stop; label trailing_stop_loss accurate with trail events present (unlike #56). Weighted exit 0.18896 = 0.852R. Gross +16.871, fees ~1.122 actual (0.045% both legs both exits; DB fee_open_cost 0.111 is the standing margin-based field), funding -0.0621 paid, net +15.687. Weighted avg exit 0.18942/0.18850 = 0.852R.

Counterfactual: without the 1R scale-out the full trail exit at 0.18850 would be 0.697R (~+12.6 USDC net); scale-out added ~+3.05 USDC gross (~+0.15R). Reprice trail from stored peak 0.18948: 0.30% -> 0.188912 (0.836R), 0.45% actual -> 0.188627, 0.70% -> 0.188154 (0.581R). Forward 1m tape through 2026-12-29 00:00 UTC (155 bars after exit): 30-min horizon to 21:55 UTC high 0.18895 low 0.18719 last 0.18739; low 0.18684 at 22:01 UTC (-0.88% vs exit); then rallied to 0.19304 at 23:50 UTC (+2.41%) and closed 0.19177 at 00:00 UTC (+1.73%). Archive current, no missing bars.

Epoch v5 closed trades #51-#56: 6 trades, all long fd=1. Net -5.533 USDC, gross +0.753, fees 6.240, funding -0.0466, PF 0.832, WR 50%, avg weighted R -0.052. Exit split: desk_stale 2 net -20.968 avg peak 0.142R 90.1m; stop_loss 1 net -11.996 0.000R 22.9m; trailing_stop_loss 3 net +27.431 avg peak 0.825R 121.7m. Descriptive only.
