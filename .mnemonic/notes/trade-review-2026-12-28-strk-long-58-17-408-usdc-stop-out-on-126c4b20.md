---
title: >-
  Trade review 2026-12-28 STRK long #58: -17.408 USDC stop-out on stale-zone
  entry (v5 guard gap)
tags:
  - freqtrade
  - desk
  - trade-review
  - strk
  - stale-snapshot
  - entry-guard
  - rules-v5
  - logic-bug
lifecycle: permanent
createdAt: '2026-12-29T02:26:22.731Z'
updatedAt: '2026-12-29T13:45:53.745Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-28-ltc-long-57-5-715-usdc-trail-exit-kn-d2a956f8
    type: related-to
  - id: trade-review-2026-12-29-dym-long-59-0-1869-usdc-desk-stale-k-2f7258d6
    type: related-to
memoryVersion: 1
---
Trade #58 STRK/USDC:USDC long closed 2026-12-29 02:00:22 UTC (2026-12-28 18:00 PST). Dry run, rules v5, cycle 40d9209a54b9, fd=1. Net -17.408 USDC (-7.02% margin, -2.34% notional, 0.176% equity). Exit management followed knobs (initial stop hit), but the entry is a v5 guard gap: filled outside the planned zone from a stale snapshot.

Opened 01:07:57 UTC (17:07 PST), held 52.4 min. Technician wrote a short in trend_down (STRK 20h breakdown), faded to long, zone [0.0544, 0.0549], stop 0.02, target 0.0558, confidence 0.70. Backtest 106 trades, PF 1.35, Sharpe 4.94, exp +0.34%, MC 87.5%, WF 1.0 stable; primary STRK 31 trades exp +0.71%. Sentiment +0.2. Committee agree 0.75, leverage 3.0 (exchange max 5.0), stop 0.02. Risk approved margin 247.80, risk_amount 14.87 at 3x, equity 9911.84, 1 open position (LTC #57 long at 247.73 margin). Execute filled 13389.5 @ 0.05552 at 01:07:57.

ENTRY ANOMALY (logic bug): the scan refresh ran 00:56:47 with last bar 00:55:00; STRK snapshot mark came from the 00:55 bar close 0.05469. Pre-entry guard ran after the technician at 01:04:47, so archive_age 9.8 min <= 10 min limit passed and mark 0.05469 was inside zone, zone_drift 0.0, reward check 1.052R passed (target 0.0558 vs zone_mid 0.05465). Committee at 01:07:56 and execute at 01:07:57 reused the same market_context (mark 0.05469, age 9.8) with no fresh snapshot check. By then 1m archive shows STRK 0.05506 at 01:04, 0.05556 at 01:06, 0.05551 close at 01:07; the fill 0.05552 was 1.13% above zone high 0.0549 (v5 max drift 0.5%) and 1.52% above the recorded mark, and the snapshot was ~12.9 min old (>10). At the fill the faded target 0.0558 was only +0.25R away. Root cause: freshness/zone check is time-of-checked once after the technician; 3m10s pipeline aged it past the limit, and execute() calls forceenter with no price/zone re-check.

Exit: stop 0.0544096 (entry*0.98), stop_events initial only; peak max_rate 0.05573 at 01:19 UTC = +0.189R (never reached 0.5R BE or 0.7R trail); MAE min_rate 0.05429 = -1.108R. 02:00 UTC candle low 0.05428 traded through the stop; fill 0.05427 (requested 0.05429), 0.257% below stop, normal stop-market slippage. Labels accurate (stop_loss, is_stop_loss_trailing=0). Gross -16.737, actual fees 0.662 (0.045% both legs), funding -0.0091 paid, net -17.408. No scale-out (peak <1R).

Counterfactual: entering at zone mid 0.05465 (or stale mark 0.05469) puts the stop at 0.053557/0.053596; the lowest prints after entry were 0.05428 (02:00) and 0.05420 (02:02), so the stop would not have been hit; at 02:02 close 0.05436 the trade would be ~-0.27R (~-3.9 USDC gross) instead of -1.126R. No legal lock/trail setting changes the exit at the actual fill because peak 0.189R < 0.5R. Forward 1m archive currently ends at 02:02 UTC (refresh after close minute): 02:01 bar O0.05425 H0.05438 L0.05425 C0.05427; 02:02 O0.05431 H0.05436 L0.05420 C0.05436. The 30-min horizon ends 02:30 UTC and the second archive-watch refresh has not run (now 02:24 UTC), so bars after 02:02 are pending, not a permanent gap.

Recommendation (not applied): re-read a fresh 1m snapshot and re-run snapshot_problem + zone drift/target checks immediately before forceenter (or reserve pipeline headroom in max_snapshot_age_min and refresh the coin after the technician if age is near the limit). Also note committee wording: reason cites liquidation at 5x while leverage is 3x; size_hint quotes 2.5% equity ~247.80 risk on a 2% stop and 743.45 margin cap, inconsistent with the guard's 247.80 per-slot margin / 14.87 risk (same wording mismatch as #54/#55, no order impact).

Epoch v5 closed #51-#58 (7 closed, #57 LTC open): net -22.941 USDC, gross -15.983, fees 6.902, funding -0.0557, PF 0.545, win rate 42.9%, avg weighted R -0.206. Exit split: desk_stale 2 net -20.968 avg peak 0.142R 90.1m; stop_loss 2 net -29.403 avg peak 0.095R 37.6m; trailing_stop_loss 3 net +27.431 avg peak 0.825R 121.7m. All long fd=1. Descriptive only.
