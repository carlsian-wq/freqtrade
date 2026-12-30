---
title: >-
  Trade review 2026-12-28 ENA long #56: +0.505 USDC on fee-BE lock, labelled
  trailing_stop_loss
tags:
  - freqtrade
  - desk
  - trade-review
  - ena
  - be-lock
  - trailing-stop
  - label-bug
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-28T21:03:17.583Z'
updatedAt: '2026-12-30T04:05:57.770Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: related-to
memoryVersion: 1
---
Trade #56 ENA/USDC:USDC long closed at 2026-12-28 20:53:28 UTC (12:53 PST). Dry run, rules v5, cycle d9a2ef985ac0, fd=1. Net +0.505 USDC (+0.204% on margin). Followed the v5 knobs; the exit_reason label is wrong.

Opened 19:18:58 UTC (11:18 PST), held 94.5 min. Technician wrote a short in trend_down (-7.58% day), faded to long, zone [0.1204, 0.1214], target 0.1238, confidence 0.6. Entry guard: mark 0.12065, archive age 2.5 min, zone drift 0. Fill 0.12108 inside the zone, stake 247.41 USDC at 5x (exchange cap 10x), one 0.0220 stop (1R = 0.00266376), risk 27.21 USDC. Backtest 89 trades PF 1.18 Sharpe 2.46 MC P(profit) 71.1% WF stable. Sentiment +0.6. Committee agree 0.65 while noting primary ENA expectancy -0.0058 over 15 trades.

Path: stored min_rate 0.12092 (-0.060R). BE lock armed at 0.5R on the 20:23:51 UTC tick with stop moved from 0.11841624 to 0.12124951 (entry plus 0.09% fees and 0.05% cushion). Peak max_rate 0.12252 at 20:25 UTC = +0.5406R. Trail arm is 0.7R = 0.122945, never reached, so no trail event in stop_events.jsonl. Exit was the BE lock: stop 0.12125, fill 0.12124 (one tick below; the 20:53 minute low 0.12116 traded through the stop). Gross price PnL +1.63 USDC, fees 1.11, funding 0.0155 paid, net +0.505.

Label quirk (same pattern as XPL short #17): trades.exit_reason is trailing_stop_loss and is_stop_loss_trailing=1, but the trail never tightened. Freqtrade labels the stop that way once custom_stoploss has moved the stop. The engine behaviour is correct BE-lock; only the label/exit order tag is wrong. Recommended dashboard label fix only; not applied.

Counterfactual: at the stored peak 0.12252, a trail arming at 0.5R with the 0.45% distance (0.000551 > ATR 0.000334) would have set the stop at 0.121969, ~0.00073 (+0.27R, ~+7.4 USDC gross) better than the 0.12124 exit. Knob change only, not applied.

Forward tape: 1m archive at review time ends 21:00 UTC (7 bars after the exit minute; now 21:02 UTC). ENA bounced 0.12116 to 0.12203 at 21:00, up for the long but still below the peak 0.12252 and the 0.7R arm 0.122945. The 30-minute horizon ends 21:23 UTC and the second archive-watch refresh has not landed, so bars after 21:00 are missing, not a permanent gap.

Epoch v5, closed trades #51-56: 5 closed (#55 open), net -21.22 USDC, PF 0.356, win rate 40%, avg gross R -0.23. Descriptive only.
