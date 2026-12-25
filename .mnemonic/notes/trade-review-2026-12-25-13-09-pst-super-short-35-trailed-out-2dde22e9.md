---
title: >-
  Trade review 2026-12-25 13:09 PST: SUPER short 35 trailed out +0.54R under
  rules v3
tags:
  - freqtrade
  - desk
  - trade-review
  - super
lifecycle: permanent
createdAt: '2026-12-25T21:11:01.394Z'
updatedAt: '2026-12-25T21:11:04.838Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
  - id: trade-review-2026-12-25-09-48-pst-super-short-34-stopped-1r--92ee925b
    type: related-to
memoryVersion: 1
---
Report-only review of SUPER short trade 35, dry run, rules v3. Window is this one round trip: opened 2026-12-25 20:10:17 UTC (12:10 PST), closed 2026-12-25 21:00:37 UTC (13:00 PST), about 8 minutes before the 13:09 PST review. Sources: tradesv3.dryrun.sqlite, orders, user_data/desk/journal.jsonl cycle 9ef9194228fe plus the close row on cycle 3957236c922d, stop_events.jsonl, desk_state.json, and the SUPER 1m archive through 21:02 UTC. No config, strategy, journal, or state change.

Headline: 1 short, net +8.329 USDC (close_profit 3.366%), price result +0.54R, peak +0.78R, MAE 0.11R, hold 50 minutes, exit trailing_stop_loss. Win rate on this window is one win, so profit factor is not meaningful. Descriptive only.

Plan match: technician wanted long, fade fd=1 flipped it to short, and the fill was short. Entry 0.10272 sat inside the zone 0.1026-0.1029. Tag stop 2.40% equals the committee and risk stop. Leverage 3 equals the requested leverage and SUPER's exchange maximum. Risk approved margin 247.75 USDC and risk 17.84 USDC; the fill stake was 247.56 because the amount rounded to 7230. The committee size hint said about 991 USDC, which is the whole 10% equity envelope, but the guard used one of four slots. The executed trade followed the risk decision, not that hint. trade_context, execute, risk, and the entry tag all share cycle 9ef9194228fe. The close row is journaled later under cycle 3957236c922d; join it by trade_id 35. Daily loss lock was off.

Stop path agreed with the knobs. 1R is 0.002465 (0.10272 times 0.024). Initial stop 0.10518528 is the tag stop, tighter than the -10% guard. BE lock at 12:50 PST when peak was 0.527R, stop moved down to 0.102576 (entry minus 0.09% fees minus 0.05% cushion). Trail armed at 12:56 PST at peak 0.746R, then tightened at 12:58 PST to 0.101274. The database stop 0.10125 matches a later tick at the stored min_rate 0.1008 (0.45% trail). That last nudge was smaller than the 0.05% log threshold in log_stop_event, so the missing line is the filter, not a skipped ratchet. The stop only tightened. No scale-out (peak under 1R). No signal flip (fd=1 and the exit was the trail).

The 21:00 UTC candle traded 0.10105-0.10149, through the 0.10125 stop. The cover filled at 0.1014, about 0.06R of slippage, inside that candle. Not a bug.

Forward path: the close refresh has run (archive last bar 21:02 UTC, no gap). Only two minutes after the exit exist (21:01 close 0.10149, 21:02 close 0.10162). The 30-minute horizon job is still queued for 21:31:52 UTC (13:31 PST). The missing tail is not a permanent gap.

Counterfactual from stored prices: the trail distance was 0.45% of the peak because that was wider than 1x ATR (0.000317). Without the trail, the BE stop 0.102576 was not hit by the 21:00 high 0.10149, so the trade would still have been open at review time. Do not treat that as a missed target; peak never reached 1R.

Anomaly pass: trade 35 followed the rules-v3 knobs and made money. Not a logic bug. No change recommended.

Epoch: 2026-12-25 20:10-21:00 UTC, rules v3, count 1, net +8.329 USDC, one win, decision no change.
