---
title: desk_stale never ran because use_exit_signal was false
tags:
  - freqtrade
  - desk
  - stops
  - stale
lifecycle: permanent
createdAt: '2026-12-25T14:42:51.649Z'
updatedAt: '2026-12-26T01:54:32.598Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-25-06-35-pst-overnight-five-shorts-net--eaa1838c
    type: related-to
  - id: trade-review-2026-12-25-08-10-pst-super-short-33-closed-32s--2338fb96
    type: related-to
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: trade-review-2026-12-25-17-53-pst-eth-short-36-closed-by-des-d488420f
    type: related-to
memoryVersion: 1
---
XRP short 27 (dry run, 2026-12-24 16:20 PST to 2026-12-25 01:44 PST) held with peak 0.13R and stopped for -21.65 USDC. desk_stale should have exited near 17:50 PST at about -0.38R. DeskStrategy.custom_exit already returned desk_stale when called directly. The bot never called it.

Cause: Freqtrade should_exit only calls custom_exit inside if self.use_exit_signal. DeskStrategy set use_exit_signal = False to suppress indicator exits. That also disabled desk_stale, desk_max_hold, desk_tp_7R, desk_max_loss, desk_signal_flip, and desk_ltf_reversion.

Fixed 2026-12-25 06:41 PST. use_exit_signal is now True. populate_exit_trend still sets no exit column, so there are no indicator exits. exit_profit_only stays false so a stale exit can close a trade that is still red. The 90-minute and 0.25R knobs were not changed. The running freqtrade process must be restarted to load the strategy. The desk cycle process does not load this file. The handoff zip desk-handoff-2026-12-13.zip includes the fix. Test: tests/desk/test_strategy.py test_use_exit_signal_is_required_for_custom_exit and test_stale_exit_for_unworked_short.
