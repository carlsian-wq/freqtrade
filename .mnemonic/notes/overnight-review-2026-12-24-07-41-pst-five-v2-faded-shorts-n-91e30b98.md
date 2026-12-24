---
title: 'Overnight review 2026-12-24 07:41 PST: five v2 faded shorts, net -7.58'
tags:
  - freqtrade
  - desk
  - trade-review
lifecycle: permanent
createdAt: '2026-12-24T15:43:04.230Z'
updatedAt: '2026-12-24T19:30:42.832Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-23-pst-xpl-short-18-1-29-usdc-trailing--1756cd0a
    type: follows
  - id: desk-refuses-a-second-order-when-that-pair-is-already-open-e6e55504
    type: related-to
memoryVersion: 1
---
Dry-run overnight window 2026-12-24 05:17-15:37 UTC (2026-12-23 21:17 PST to 2026-12-24 07:37 PST). Five closed trades, all rules v2, all fd=1 shorts. Sources: tradesv3.dryrun.sqlite, stop_events.jsonl, active journal. Descriptive only. Epoch-001 stays open. XPL #18 was already reviewed.

Net realized -7.58 USDC. Wins XPL #18 +1.29, ONDO #19 +21.98, JUP #21 +0.62. Losses PUMP #20 -20.51, APT #22 -10.96. Profit factor about 0.76. No longs.

PUMP #20 and APT #22 were hard initial stops. Peaks were 0.10R and 0.23R, so breakeven never armed. Holds 43 min and 1h 17m, so the 90-minute stale rule did not apply. Those losses followed the knobs.

ONDO #19 added a second short at 01:22 PST (7,495 at 0.16579 onto 7,528 at 0.16546). The stop event moved from 0.168438 to 0.168601, which is looser, equal to the blended entry times 1.018. Later BE at 0.50R and the 0.45% trail tightened correctly and the exit at 04:56 PST was +0.54R in price.

JUP #21 added 3,683 at 0.20268 onto the existing short at 07:26 PST. A be_lock to 0.20218654 (the v2 fee-plus-cushion price) was immediately replaced by an initial stop at 0.20619388 because that callback saw open_rate 0.20225 and peak only 0.474R. Four seconds later the BE lock was restored off the blended 0.20247 rate. The close at 07:37 PST was the BE lock, about +0.07R. Freqtrade labeled it trailing_stop_loss; there is no trail event and peak was 0.53R, under 0.7R.

Recommend, do not apply: a same-pair add must not replace a tighter absolute stop with a newly computed initial stop, and peak R must not be recomputed off a flickering open_rate. PUMP #23 was still open at the review and is not in this scorecard.
