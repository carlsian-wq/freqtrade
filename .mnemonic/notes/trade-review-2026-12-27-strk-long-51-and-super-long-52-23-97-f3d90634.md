---
title: >-
  Trade review 2026-12-27 STRK long #51 and SUPER long #52: -23.97 USDC, knobs
  followed
tags:
  - freqtrade
  - desk
  - trade-review
  - strk
  - super
  - desk-stale
  - stop-loss
  - rules-v5
lifecycle: permanent
createdAt: '2026-12-27T23:42:33.239Z'
updatedAt: '2026-12-28T05:10:19.132Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-deterministic-entry-guard-fresh-1m-snapshot-and-entry-z-eb5c7436
    type: related-to
  - id: trade-review-2026-12-27-kaito-long-50-0-1377-usdc-be-lock-ex-e84666cb
    type: related-to
  - id: desk-closed-trades-table-hid-trades-past-50-by-loading-the-o-07c0dab6
    type: related-to
  - id: trade-review-2026-12-27-strk-long-53-11-24-usdc-trail-exit-k-53a1ebb2
    type: related-to
memoryVersion: 1
---
Report-only review of dry-run trades 51 and 52, the first two closed trades under journal rules v5. Window 2026-12-27 21:18:56Z to 23:26:32Z (13:18-15:26 PST). Net -23.9669 USDC, 0/2 wins, profit factor 0. Both were faded longs (fd=1). No exit-logic bug. No config, strategy, journal, or state change.

## Scorecard

- #51 STRK/USDC long, cycle 355cddb3398a, tag desk:355cddb3398a:sl=0.0376:fd=1. Open 0.06025 at 21:18:56Z, close 0.05972 at 22:49:02Z (90.10 min). Exit desk_stale. 5x, margin 247.93 USDC, risk at stop 46.61 USDC (0.47% of 9917 equity; the 10%/4 per-position margin cap bound, not the 2.5% risk budget). Net -11.9710 USDC = -0.234R price / -0.257R dollars. Peak +0.141R (max_rate 0.06057), MAE -0.349R (min_rate 0.05946). Fees about 1.111 USDC, funding credit +0.046 USDC. One entry and one exit.
- #52 SUPER/USDC long, cycle 85cba640dfc1, tag desk:85cba640dfc1:sl=0.0140:fd=1. Open 0.095898 at 23:03:41Z, close 0.094435 at 23:26:32Z (22.86 min). Exit stop_loss. 3x exchange max, margin 247.63, risk at stop 10.40 USDC (0.105% of 9905 equity). Net -11.9958 USDC = -1.090R price / -1.153R dollars. DB peak 0.00R (max_rate equals entry); 1m archive high 0.095978 is only +0.06R. MAE -1.093R. Fees about 0.663 USDC, funding 0 (no funding timestamp crossed). One entry and one exit.
- Parent cycles recorded max_snapshot_age_min 10, max_entry_zone_drift 0.005, max leverage 5, 10% equity, 4 positions, 2.5% risk. Daily lock was off (day 2026-12-27, day-start equity 9900.71).

## Plan match

- v5 guard passed both. STRK mark 0.06004 inside zone [0.05995, 0.06013], archive age 3.1 min, zone_drift 0. Fill 0.06025 is 0.20% above the zone high, inside the 0.50% band. Not the KAITO #50 pattern.
- SUPER mark 0.095664 inside zone [0.0956, 0.096], age 5.8 min, zone_drift 0. Fill 0.095898 is inside the zone.
- Technician side was short on both; fade applied; executed side is the faded long. Signal flip did not fire (fd=1). Stops never ratcheted: stop_events has only the initial row (STRK 0.0579846, SUPER 0.09455543). DB initial_stop_loss is the Freqtrade -10% leveraged guard, not the desk stop.
- STRK stale preconditions met: hold 90.10 min >= 90 and peak 0.141R < 0.25R. Live stop was still the initial desk stop, well below the fill. 1m archive confirms high 0.06058 and low 0.05946.
- SUPER stop was the untouched initial desk stop. Bot exit rate 0.094431 (order-book bid; exit_pricing use_order_book true, price_side other) was through 0.094556, fill 0.094435 (-1.09R, about 0.09R of book slippage). The 1m trade-candle low that minute was 0.094778, which did not reach the stop. That is the book versus the trade candle on a thin name (long zero-volume stretches), not a loosened stop. First stop check already showed r_now -0.109 because the entry spread was about 0.11R of the 1.4% stop.

## Counterfactual

- Neither peak could arm BE (0.5R) or the trail (0.7R). No live lock/trail setting would have changed the exit.
- STRK forward path is only 31 minutes (22:49Z through 23:20Z), not 60. High 0.06005 still below entry, low 0.05954, last 0.05968 versus exit 0.05972. Stale did not dodge the stop and did not give up a reclaim. Bars after 23:20Z were not in the archive.
- SUPER forward path is only the exit minute 23:26Z. The +30 minute archive refresh was not in the file yet. If the stop had required the trade-candle low, the trade would still have been open at 0.094778 (about -0.83R) with no further bars.

## Anomaly pass

- #51 and #52 exits followed the knobs. Not logic bugs. Do not change stops, stale, or sizing.
- SUPER sentiment score +0.6 is not evidence about the perp. Stored headlines are generic "super" matches (super app, super intelligence, Super Inu, Super PACs) from the Google News ticker query. The committee cited +0.60. The agent is supposed to score that pair or return 0. This did not cause the stop. Recommend, do not apply: disambiguate ambiguous tickers before a non-zero score can support a side.
- Do not flag the SUPER primary basket block (10 trades, 10% win rate, negative expectancy, 10% share). The basket gate passed (PF 1.59, Sharpe 6.40, walk-forward stable, MC P(profit) 95%) and a small primary share is not a red flag.
- #52 has no journal close row yet. Last journal line is 23:20:27Z, before the 23:26:32Z fill. The next cycle's close sync should append it. #51 close is already journaled. Not a bug.

Epoch: rules v5, n=2, PF 0, win rate 0, net -23.97 USDC. Descriptive only.
