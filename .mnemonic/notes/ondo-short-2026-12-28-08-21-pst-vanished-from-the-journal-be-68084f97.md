---
title: >-
  ONDO short 2026-12-28 08:21 PST vanished from the journal because the
  technician JSON was unquoted
tags:
  - freqtrade
  - desk
  - journal
  - ondo
  - dashboard
lifecycle: permanent
createdAt: '2026-12-28T16:27:36.850Z'
updatedAt: '2026-12-28T16:31:04.329Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
Cycle c300d3804548 ended 2026-12-28 16:21:31Z (08:21 PST) on ONDO short, review cycle ac9a75b13c61. The technician returned a valid-looking short (zone \[0.1444, 0.14475], stop 0.022, targets 0.1413 and 0.1392) but the rationale value was not a quoted JSON string. Parser error: Expecting value line 9 column 16. The desk logged technician/error and did not fade or submit. That fail-closed stop is correct. reviewed 6, agreed 0, submitted 0.

The Desk journal tab hid it. cycle_reviews only kept a card that had a parsed technician, backtest, sentiment, committee, close, or skip reason. An error row sets none of those. desk/report.py now keeps decision=error reviews and copies the error row's pair and side. The card reads ONDO/USDC:USDC SHORT, Decision: ERROR at the technician stage. Test tests/desk/test_report.py, 20 passed. Refresh dashboard port 8510. No bot restart.

## Parser repair

2026-12-28 08:30 PST: desk/orchestrator.py quotes an unquoted JSON string value after the existing comma and brace repairs, and only after a strict parse fails. The stored ONDO output from cycle ac9a75b13c61 now parses (zone \[0.1444, 0.14475], stop 0.022, targets 0.1413 and 0.1392). A reply that still is not an object stays fail-closed and still shows the ERROR card. Not a rules-version bump. The 08:21 review was not replayed. The next desk cycle loads the repair in a fresh process.
