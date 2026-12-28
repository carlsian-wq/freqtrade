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
updatedAt: '2026-12-28T16:27:36.850Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
Cycle c300d3804548 ended 2026-12-28 16:21:31Z (08:21 PST) on ONDO short, review cycle ac9a75b13c61. The technician returned a valid-looking short (zone [0.1444, 0.14475], stop 0.022, targets 0.1413 and 0.1392) but the rationale value was not a quoted JSON string. Parser error: Expecting value line 9 column 16. The desk logged technician/error and did not fade or submit. That fail-closed stop is correct. reviewed 6, agreed 0, submitted 0.

The Desk journal tab hid it. cycle_reviews only kept a card that had a parsed technician, backtest, sentiment, committee, close, or skip reason. An error row sets none of those. desk/report.py now keeps decision=error reviews and copies the error row's pair and side. The card reads ONDO/USDC:USDC SHORT, Decision: ERROR at the technician stage. Test tests/desk/test_report.py, 20 passed. Refresh dashboard port 8510. No bot restart.
