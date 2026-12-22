---
title: Desk_Cycle scheduled task on BOT-HOUSE - and why non-elevated queries hide it
tags:
  - freqtrade
  - desk
  - scheduler
  - windows-task-scheduler
  - bot-house
lifecycle: permanent
createdAt: '2026-12-22T16:55:17.713Z'
updatedAt: '2026-12-22T16:55:18.870Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
memoryVersion: 1
---
# Desk_Cycle scheduled task (BOT-HOUSE-A7-MAX)

Exists since 2026-12-13. Verified on 2026-12-22 with an elevated `schtasks /Query /TN "Desk_Cycle" /V /FO LIST`:

- Folder `\`, runs as `BOT-HOUSE-A7-MA\c_sia`, Logon Mode Interactive/Background.
- Schedule: One Time Only + minute repetition, start 07:40, **every 15 minutes**, 3h execution limit, Enabled.
- Action: `C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\Users\c_sia\Documents\GitHub\freqtrade\scripts\run_desk_schedule.ps1 -Submit`.
- `-Submit` means scheduled cycles can open trades, not just review.

The four scan windows are NOT task triggers - they live in `desk/schedule.py` (US open +-1h weekdays, Tokyo open +1h, Tokyo Monday pre-open; matched within 7.5 min). The task just ticks every 15 minutes and `run_desk_schedule.ps1` -> `desk schedule --run` gates each tick.

## Pitfall: non-elevated queries silently hide it

`schtasks /Query`, `Get-ScheduledTask` and the disk XML search in a NON-elevated session did not list `Desk_Cycle`, while `taskschd.msc` (GUI) and the elevated `schtasks` do. Do not conclude a task is absent from a non-elevated query - verify elevated or in the GUI. The Task Scheduler summary also shows it in "Active Tasks" with its next run time.

## Why it mattered

On 2026-12-22 the 05:30 window ran fine, but the 07:25 tick found the cycle lock held by a manual terminal run, and the runner crashed on the skip result (KeyError on `scanned`) instead of waiting; the next tick was outside the window. Fixed in `desk schedule --run`: it waits for the lock and retries while the window is open, and `cycle/start` plus the lock now record `source` (scheduled/manual), pid and start time. Uncommitted at the time of writing.
