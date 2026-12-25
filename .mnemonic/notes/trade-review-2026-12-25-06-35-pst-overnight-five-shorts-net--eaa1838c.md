---
title: >-
  Trade review 2026-12-25 06:35 PST: overnight five shorts, net +39, XRP 27
  missed stale
tags:
  - freqtrade
  - desk
  - trade-review
  - xrp
  - pump
  - zec
  - super
lifecycle: permanent
createdAt: '2026-12-25T14:38:36.691Z'
updatedAt: '2026-12-25T14:42:52.176Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-stale-never-ran-because-use-exit-signal-was-false-c8e68603
    type: related-to
memoryVersion: 1
---
Window: dry-run closes 2026-12-25 07:30-13:20 UTC (2026-12-24 23:30 PST through 2026-12-25 05:20 PST). Five rules-v2 fd=1 shorts. PUMP 23 was the prior afternoon review and is not in this scorecard. PUMP 32 was still open at 06:35 PST. Sources: tradesv3.dryrun.sqlite, journal, stop_events.jsonl, 1m archive (no gaps on the cited XRP path or the exit bars). Epoch-001 stays open. n=5, descriptive only. Daily lock was off.

Scorecard: 4 wins, 1 loss, net realized +39.01 USDC. Profit factor 2.80. Average close about +0.28R. All shorts. Stored fee fields about 2.43 USDC. Stored funding nets about -1.00, almost all from SUPER 31 at -1.28 versus cents on the others. That funding figure is stored, not diagnosed.

Exit table: XRP 27 stop_loss -21.65, peak 0.13R, hold 9h 24m. PUMP 28 trail +32.64, peak 0.74R, hold 6h 14m. PUMP 29 breakeven lock (labeled trailing_stop_loss, no trail event) +0.79, peak 0.66R, hold 3h 30m. ZEC 30 trail after a one-time 1R scale-out +18.62, peak 1.03R, hold 3h 10m. SUPER 31 trail after a one-time 1R scale-out +8.62, peak 1.23R, hold 1h 6m. Stops only tightened. Scale-outs happened once, and the post-scale stops stayed on the profit side of entry. ZEC remainder filled at 804.1 against a 801.62 trail because the 13:20 UTC bar ran to 804.9. SUPER remainder filled at 0.10448 against a 0.10436 trail on a bar that opened through the stop. Both marks traded the fill. Not stop-loosen bugs. The already-open guard skipped later same-pair reviews.

XRP short 27 is the miss. Opened 00:20 UTC at 0.80969, 1,525, 5x, tag sl=0.0160. Technician wanted a long at 0.8085-0.8120; the fade filled inside that zone. Committee 0.72, backtest 66 trades, PF 2.09, expectancy +0.67%, sentiment -0.2. Risk approved margin 247.02 and risk 19.76, no violations, book empty. The only stop event is the initial stop 0.822645. Peak from the stored low 0.80803 is 0.13R, so no breakeven lock, trail, or scale-out was due. The 09:44 UTC bar high 0.82342 traded the stop; fill 0.82322. desk_stale is 90 minutes with peak under 0.25R. Those conditions were true from about 01:50 UTC until the stop, about 8 hours. It did not fire. At 01:50 the 1m close was 0.81467, about -0.38R (about -8 USDC gross) instead of the realized -21.65. The archive has 565 bars and no gaps from entry to the stop. This does not match the stale rule. Recommend finding why custom_exit did not return desk_stale. Do not change the 90-minute or 0.25R knobs until that is known.

The other four followed the v2 stop rules. No knob change.
