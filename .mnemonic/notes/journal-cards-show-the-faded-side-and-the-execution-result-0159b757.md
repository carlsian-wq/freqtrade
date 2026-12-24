---
title: Journal cards show the faded side and the execution result
tags:
  - freqtrade
  - desk
  - journal
  - dashboard
lifecycle: permanent
createdAt: '2026-12-24T15:40:52.234Z'
updatedAt: '2026-12-24T21:36:01.379Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: loss-cooldown-is-already-same-side-apt-07-15-short-was-corre-a669ca65
    type: related-to
  - id: journal-dashboard-shows-skipped-at-pre-fade-for-the-already--42273529
    type: related-to
memoryVersion: 1
---
Desk journal cards must show the side the desk trades after a fade, not the technician's original side. A fade of a technician long is a short.

Fixed 2026-12-24 about 07:31 PST. desk/report.py applies the fade/applied row when rebuilding a review and folds risk or execute rows that execute() wrote under a separate cycle id back onto that review. dashboard.py titles the card BLOCKED, REJECTED, or SUBMITTED when that is the outcome. desk/orchestrator.py now passes the review cycle id into execute() and writes trade_context with the traded side, so new rows do not split the result off the agreement.

The background dashboard on port 8510 was stopped at the operator's request. Start it in a visible terminal with venv\Scripts\streamlit.exe run dashboard.py --server.port 8510. The trading bot was not restarted.
