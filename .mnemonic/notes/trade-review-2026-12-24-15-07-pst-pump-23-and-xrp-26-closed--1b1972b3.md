---
title: 'Trade review 2026-12-24 15:07 PST: PUMP 23 and XRP 26 closed negative'
tags:
  - freqtrade
  - desk
  - trade-review
  - pump
  - xrp
lifecycle: permanent
createdAt: '2026-12-24T23:09:07.229Z'
updatedAt: '2026-12-24T23:09:09.645Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-refuses-a-second-order-when-that-pair-is-already-open-e6e55504
    type: related-to
memoryVersion: 1
---
Window: the two dry-run shorts that closed 2026-12-24 22:13 and 22:34 UTC (14:13 and 14:34 PST). Rules v2, both fd=1. Sources: tradesv3.dryrun.sqlite trades 23 and 26 and orders 51, 55, 59-61; journal cycles f18ee8394a50, 2b81c79c8130, 6106d8878424, 8a6ba4258b0a; stop_events.jsonl; PUMP and XRP 1m archive with no gaps in the cited windows. Epoch-001 stays open. n=2, descriptive only.

Scorecard: 2 shorts, 0 wins, net realized -78.18 USDC (PUMP -71.18, XRP -6.99). Profit factor 0. Average close about -1.09R on the stored tags. Fees are present (about 0.93 on PUMP, 0.45 on XRP). Stored funding_fees +0.106 on PUMP and -0.021 on XRP.

PUMP short 23 is a logic bug whose loss already happened. Opened 15:32 UTC at 0.003050, 244,813, tag sl=0.0390. Technician wanted a long; fade traded the short. Committee agreed at 0.63, 3x, stop 3.9%, backtest 52 trades, PF 1.29, expectancy +0.59%, sentiment -0.25. Initial stop 0.00316895. Breakeven lock at 19:08 UTC, peak 0.54R, stop 0.00304573. At 19:12 a second faded short (cycle 6106d8878424, 1.7% stop, committee 0.60) was merged into the same trade: 249,964 at 0.002992. The book stayed one row, blended entry 0.003021, and the stop was rewritten to 0.00313882. Measured peak fell from 0.54R to 0.30R, so the lock disarmed. No trail and no scale-out. The 1m archive first trades through the old lock at 22:09 UTC (high 0.003050) and through the loosened stop at 22:34 (bar 0.003101-0.003172). Fill 0.003162 is inside that bar. Exit label trailing_stop_loss is Freqtrade's name for the custom stop; there is no trail event. If the lock had stayed on the original size, the 22:09 touch is about a scratch (about +1 USDC gross at 0.00304573). If the add had stayed but the lock had not loosened, the same 22:09 bar stops the full 494,777 for about -12 USDC gross instead of -71. The already-open guard now refuses this add. It was not in force at 19:12. Later cycles did skip PUMP. No further knob change.

XRP short 26 followed the knobs. Opened 20:27 UTC at 0.79455, 940, 3x, tag sl=0.0085. Technician wanted a long at 0.793-0.7965; fade traded the short inside that zone. Committee agreed at 0.60, backtest 154 trades, PF 1.16, expectancy +0.092%, sentiment -0.35. Risk approved margin 249.14 and risk 6.35, no violations, one short already open. The only stop event is the initial stop 0.80130367. Peak 0.12R (low 0.79377), so no breakeven lock, trail, or scale-out was due. The 22:13 bar high 0.80134 traded the stop; fill 0.80125 is slightly better than the stop. The next minutes ran to 0.8065, so holding through the stop was worse. Not a bug.
