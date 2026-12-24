---
title: 'Loss cooldown is already same-side; APT 07:15 short was correctly blocked'
tags:
  - freqtrade
  - desk
  - cooldown
lifecycle: permanent
createdAt: '2026-12-24T15:40:52.999Z'
updatedAt: '2026-12-24T15:40:54.995Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: journal-cards-show-the-faded-side-and-the-execution-result-0159b757
    type: related-to
memoryVersion: 1
---
The desk loss cooldown is already same-side only. loss_cooldown skips a closed trade unless its side matches the new order. A loss on a short does not block a later long in that coin. Do not change it to a whole-coin cooldown.

On 2026-12-24 at 07:15 PST the technician called APT a long. The fade flipped the order to short and the committee agreed that short (confidence 0.50, 3x, stop 1.5%). Risk approved it, then blocked it: APT short #22 had stopped out at 06:52 PST for -10.96 USDC. The 60-minute same-side cooldown therefore refused another APT short until about 07:52 PST. The dashboard card said LONG only because it printed the technician side.
