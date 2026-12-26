---
title: >-
  Desk_Archive_Watch refreshes a coin when a desk trade closes, then again after
  30 minutes
tags:
  - freqtrade
  - desk
  - archive
  - Desk_Archive_Watch
lifecycle: permanent
createdAt: '2026-12-25T18:48:08.252Z'
updatedAt: '2026-12-26T13:53:16.952Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: trade-review-2026-12-25-13-09-pst-super-short-35-trailed-out-2dde22e9
    type: related-to
  - id: trade-review-2026-12-25-17-53-pst-eth-short-36-closed-by-des-d488420f
    type: related-to
  - id: trade-review-2026-12-25-21-15-pst-dym-short-38-closed-on-the-794de88e
    type: related-to
  - id: trade-review-2026-12-26-05-51-pst-xlm-long-39-and-super-long-e497968f
    type: related-to
memoryVersion: 1
---
Desk_Archive_Watch is installed on BOT-HOUSE and running as SYSTEM. It refreshes one Hyperliquid 1-minute coin when a desk trade closes, then again 30 minutes later, so a review can see the trade and its forward path without waiting for the next hourly cycle.

Confirmed 2026-12-25 10:47 PST: schtasks task Desk_Archive_Watch, every 1 minute, Run As User SYSTEM, Logon Mode Interactive/Background, hidden, last result 0. Action is scripts\run_desk_archive_watch.ps1 -Once, which runs python -m desk archive-watch --once. It survives no logged-on user. Reinstall or remove with scripts\install_desk_archive_watch_task.ps1 (-RunAsSystem needs an elevated shell).

Behavior:

- Polls the bot REST API for the newest closed trades. Only enter_tag starting with desk: is scheduled.
- Close refresh waits until the exit minute has settled (default 75 seconds, DESK_ARCHIVE_SETTLE_SEC). Horizon refresh is 30 minutes after the close (DESK_ARCHIVE_HORIZON_MINUTES).
- Closes older than the horizon plus 20 minutes are marked seen and not fetched. The first pass marked 34 already-closed desk trades seen, including trade 34, and did not refetch them.
- State is user_data/desk/archive_watch.json (gitignored). A busy archive (exit 2) leaves the job queued. A coin that fails 3 times is dropped.
- No strategy change and no bot restart. The freqtrade process does not load this code.

Archive safety in scripts/hl_1m_archive.py, required before event-driven refreshes:

- The forming minute is dropped, so the last stored bar is the last closed minute.
- _manifest.json is merged per coin. --coins SUPER no longer erases the other coins.
- Writers hold user_data/data/archive/hyperliquid/1m/_archive.lock for the whole run. The OS releases it on crash. Parquet temp names are unique per process. --lock-wait defaults to 240 seconds. The watcher passes --lock-wait 0.
- --dry-run does not take the lock.

Handoff zip C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip was rebuilt the same day (70 entries, desk-handoff/ prefix) and includes desk/archive_watch.py, the installer, the runner, the tests, and the SYSTEM install note in CHANGELOG.md and FT-OPERATIONS.md. Code changes were still uncommitted on develop at that rebuild.

Verify: schtasks /Query /TN Desk_Archive_Watch /V /FO LIST shows SYSTEM and last result 0. After the next desk close, archive_watch.json has a close job and a later horizon job, and_manifest.json still lists every coin.
