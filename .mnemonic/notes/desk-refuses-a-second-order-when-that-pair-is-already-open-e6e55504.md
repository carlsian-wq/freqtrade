---
title: Desk refuses a second order when that pair is already open
tags:
  - freqtrade
  - desk
  - risk
  - stops
lifecycle: permanent
createdAt: '2026-12-24T19:30:41.706Z'
updatedAt: '2026-12-24T23:09:09.645Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: jup-07-26-faded-short-was-added-to-open-short-21-a4041a15
    type: related-to
  - id: overnight-review-2026-12-24-07-41-pst-five-v2-faded-shorts-n-91e30b98
    type: related-to
  - id: journal-dashboard-shows-skipped-at-pre-fade-for-the-already--42273529
    type: related-to
  - id: trade-review-2026-12-24-15-07-pst-pump-23-and-xrp-26-closed--1b1972b3
    type: related-to
memoryVersion: 1
---
Freqtrade merges a second forceenter for a pair into the existing trade. That rewrites the average and can replace a tighter stop with a new initial stop. Seen on ONDO #19, JUP #21, and PUMP #23.

PUMP short #23 opened 2026-12-24 07:32 PST at 0.003050 with a 3.9% stop. The breakeven lock at 11:08 moved the stop to 0.003046. At 11:12 another faded PUMP short added 249,964 coins at 0.002992 into the same trade. The stop was rewritten to 0.003139 (the old 3.9% tag on the new average 0.003021) and the measured peak fell from 0.54R to 0.30R, so the lock disarmed. The book still showed one row.

Fixed the same day. desk/orchestrator.py review() drops the pair before the technician with status already_open. execute() blocks after risk approval and does not call forceenter. Either side of an open pair is refused. The journal reason names the pair, side, and trade id. The live PUMP #23 stop was not changed; only later orders are refused. Each cycle is a new process, so no bot restart is required. The handoff zip desk-handoff-2026-12-13.zip includes the guard.
