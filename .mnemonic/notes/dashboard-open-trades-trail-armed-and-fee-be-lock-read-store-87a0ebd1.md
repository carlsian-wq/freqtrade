---
title: 'Dashboard open trades: Trail armed and fee_be_lock read stored stop events'
tags:
  - freqtrade
  - dashboard
  - streamlit
  - stop-management
  - archive
lifecycle: permanent
createdAt: '2026-12-23T15:18:52.823Z'
updatedAt: '2026-12-24T02:30:51.976Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
memoryVersion: 1
---
# Dashboard stop-arm columns (2026-12-23)

`dashboard.py` (port 8510) Open trades table has two On/Off columns after Peak R, mirroring hyperliquid-bot's paper trades tab:

- `fee_be_lock`: ON once `user_data/desk/stop_events.jsonl` has a stored `be_lock` (or `trail`) event for the trade id.
- `Trail armed`: ON after a stored `trail` event, or when the trade row's `is_stop_loss_trailing` is set.

Stored readings only - neither is recomputed from the live mark, so a price the engine has not written cannot flash an arm that then disappears. `_stop_armed()` builds the per-trade state once per `_open_frame()`.

Committed as `4fa1de3d9` and included in `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`.

## Archive read race (same day)

A post-exit counterfactual read TRUMP's 1m parquet and found it ended at 14:11 UTC - it looked like the archive was stale. It was not: the cycle's refresh rewrote the file at 15:03 UTC while the read was in flight. Check `_archive.log` (`done ok=42 failed=0`, last=...) and re-read before concluding the archive is stale or 'fixing' it.
