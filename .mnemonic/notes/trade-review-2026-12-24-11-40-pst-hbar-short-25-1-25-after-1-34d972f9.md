---
title: >-
  Trade review 2026-12-24 11:40 PST: HBAR short #25 +1.25 after 1R scale-out and
  BE lock
tags:
  - freqtrade
  - desk
  - trade-review
  - hbar
lifecycle: permanent
createdAt: '2026-12-24T19:41:12.577Z'
updatedAt: '2026-12-24T19:41:12.577Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
memoryVersion: 1
---
HBAR/USDC short #25 (dry run, rules v2) closed +1.254 USDC at 2026-12-24 19:33:43 UTC (11:33 PST). Opened 19:26:34 UTC (11:26 PST). Hold 7 minutes. Tag desk:65068220834d:sl=0.0034:fd=1. Sources: tradesv3.dryrun.sqlite orders 56-58, stop_events.jsonl, active journal cycle 65068220834d. One trade, descriptive only. Epoch-001 stays open.

Technician said long at zone 0.04710-0.04722 with a 0.34% stop. Fade traded the short. Committee agreed at 0.68 confidence, 3x, stop 0.0034. Backtest 222 trades, win rate 0.135, profit factor 1.12, expectancy +0.000439, not a low sample. Sentiment -0.3. Risk approved margin 249.27 and risk 2.54. The market fill was 15,920 HBAR at 0.046959, slightly under the zone. One entry.

1R is 0.046959 times 0.0034 = 0.0001597, about 2.54 USDC gross. Initial stop 0.04711866 matches entry times 1.0034. BE lock at peak 0.526R (11:30:06 PST) moved the stop to 0.04689326, which is entry times (1 - 0.0009 - 0.0005). The stop only tightened.

Half scaled out once at 11:30:28 PST, 7,960 at 0.046765, about 1.22R. The stored low 0.046737 is 1.39R, so the 1R scale-out precondition was met and it happened only once. The 0.45% trail is wider than the BE lock at that low (trail would sit near 0.04695, looser than 0.046893), so no trail event is expected and none was logged. The remainder, 7,960, stopped at 0.046911 at 11:33 PST. That is 0.038% through the BE lock and still below entry. Freqtrade labeled it trailing_stop_loss. Realized +1.254 matches price gross on both exits minus 0.045% taker fees on all three fills. Funding was 0.

Not a bug. The tight 0.34% stop is why 1R and the lock both happened inside 7 minutes. No knob change.
