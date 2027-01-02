---
title: Journal dashboard shows SKIPPED at pre-fade for the already-open guard
tags:
  - freqtrade
  - desk
  - journal
  - dashboard
lifecycle: permanent
createdAt: '2026-12-24T21:36:00.294Z'
updatedAt: '2027-01-02T02:33:11.906Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-refuses-a-second-order-when-that-pair-is-already-open-e6e55504
    type: related-to
  - id: journal-cards-show-the-faded-side-and-the-execution-result-0159b757
    type: related-to
  - id: desk-fix-2027-01-01-manual-cycle-setup-briefs-show-pair-side-81004e6c
    type: related-to
memoryVersion: 1
---
The already-open guard writes a skipped journal row before the technician. The dashboard only built cards for reviews that reached technician, backtest, sentiment, committee, or a close, so the 2026-12-24 13:00 PST PUMP drop was invisible on the Desk journal tab.

Fixed the same day in desk/report.py. cycle_reviews keeps a skipped review. The card headline uses the journal pair and the scout candidate side. A drop with no technician says SKIPPED at pre-fade plus the stored reason, because the fade has not run. A skip after the fade still says SKIPPED at pre-entry. A pure skip does not add a Backtest: not run line. Test: tests/desk/test_report.py test_already_open_skip_is_a_dashboard_card. The handoff zip desk-handoff-2026-12-13.zip includes this card. Restart the dashboard on port 8510 to see it. Expected PUMP card: PUMP/USDC:USDC LONG and SKIPPED at pre-fade - already open: PUMP/USDC:USDC short trade 23.

The 13:00 PST cycle 82da27e1 still screened six names: PUMP, STRK, ZEC, INJ, XLM, HBAR. PUMP was the only pre-fade skip. The other five reached the technician, faded to short, and stopped with short slots full (2/2). Summary was 6 candidates, 6 reviewed, 0 agreed.
