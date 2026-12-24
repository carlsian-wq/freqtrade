---
title: 'JUP 07:26 faded short was added to open short #21'
tags:
  - freqtrade
  - desk
  - trade-review
  - jup
lifecycle: permanent
createdAt: '2026-12-24T15:40:53.784Z'
updatedAt: '2026-12-24T19:30:42.287Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: journal-cards-show-the-faded-side-and-the-execution-result-0159b757
    type: example-of
  - id: overnight-review-2026-12-24-07-41-pst-five-v2-faded-shorts-n-91e30b98
    type: related-to
  - id: desk-refuses-a-second-order-when-that-pair-is-already-open-e6e55504
    type: related-to
memoryVersion: 1
---
The 2026-12-24 07:26 PST JUP committee agreement was a faded short, not a new long. The technician said long. The fade traded short. The committee agreed at confidence 0.72, 3x, stop 1.3%. Risk approved about 249 USDC margin.

Execute submitted and Freqtrade merged the order into the already-open JUP short #21 (opened 02:16 PST, first sell 3,681 at 0.20225). The second sell was 3,683 at 0.20268. Trade #21 is now 7,364 JUP, stake about 497 USDC, still one open row, original enter tag desk:1b87d20610e8:sl=0.0195:fd=1. No second open appears on the book. The journal card said LONG until the fade-label fix.
