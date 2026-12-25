---
title: Desk journal archives by Pacific day and rules version (v1 to v3)
tags:
  - freqtrade
  - desk
  - journal
  - archive
lifecycle: permanent
createdAt: '2026-12-24T04:22:37.037Z'
updatedAt: '2026-12-25T17:40:57.733Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: dashboard-open-trades-table-fixed-column-order-and-profit-us-3a79fd8e
    type: related-to
memoryVersion: 1
---
The freqtrade desk decision journal rotates completed Pacific days and older rules versions into user_data/desk/archive/. The first rotation completed 2026-12-23 20:32 PST, and the rules v3 rotation completed 2026-12-25 08:51 PST, archiving all v2 rows and leaving the active journal empty for new v3 rows.

## Scheme

- Active file stays user_data/desk/journal.jsonl. Archives are sibling files named journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl.
- Threshold is 2,500 lines. Automatic rotation runs after a completed cycle and archives only finished prior Pacific days. The current Pacific day stays active. A rotation warning never fails a completed cycle.
- rules_version is the rules generation, not the epoch. Bump it for entry, exit, stop, risk, decision-rule, or major bug-fix changes. A row with no rules_version counts as v1.
- Current generation is v3 (2026-12-25): fade skip for fd=1 trades, full-candle desk_signal_flip delay, and per-pair Hyperliquid exchange maximum leverage cap. v2 was the 2026-12-23 18:58:57 PST BE-lock slippage cushion and Trail armed label fix (cut at journal timestamps at or after 2026-12-24T02:58:57Z). Epoch-001 stays open; bug fixes do not reset the epoch.
- journal rotate --reason rules archives older-version rows, including rows from the current Pacific day. --dry-run writes nothing. Rotation refuses a live cycle.lock, never splits a JSONL line or a cycle, uses .journal.lock, temp files, SHA-256 and line-count checks, a recovery marker, and a one-time journal.pre-rotation.bak.
- Recent read(limit=N) already falls back into archives. Full history is journal --include-archive and journal check --include-archive. sync_closes dedupes against archived close rows. Trade reviews must read the archive directory, not only the active file.
- A zero-byte active journal is valid and reports 0 lines; check treats it like a missing active file.
- stop_events.jsonl stays unrotated until about 2 MB or 10,000 lines, and only with the bot stopped. desk-bot.log already uses the built-in 10 MB by 10 rotating handler.

## Migrations applied

- 2026-12-23 20:32 PST: cycle.lock was absent at 20:31 PST. No cycle straddled the 2026-12-24T02:58:57Z restart. Stamped 67 post-restart rows with rules_version 2 and left the 3,253 earlier rows as implicit v1. Archive: journal_0001_v1_20261212-20261223.jsonl (3,253 lines, sha256 43350035d6ab76160213da42dc0acbf143694394e49ab0966f4cf179b711cf7c). Active: 67 rows. Check OK: 3,320 lines (v1 3,253, v2 67).
- 2026-12-25 08:51 PST: bumped CURRENT_RULES_VERSION to 3 and fixed empty-file handling in DecisionJournal._inspect_file. No cycle.lock, .journal.lock or rotation marker was present. Archived all 1,244 v2 rows as journal_0002_v2_20261223-20261225.jsonl (1,244 lines, 1,076,317 bytes, sha256 5e867eae54a0f591b26cc05f8af8e6a4cde74128c93abb546ba0c43b3d129c6f). Active journal: 0 lines, 0 bytes. journal check --include-archive OK: 4,497 lines (v1 3,253, v2 1,244). Next archive sequence is 0003; the next desk cycle appends v3 rows.
- One-time backup user_data/desk/archive/journal.pre-rotation.bak remains the 2026-12-23 original copy. Do not rotate archived ranges again.

## Commands

- python -m desk journal archives
- python -m desk journal check --include-archive
- python -m desk journal rotate --dry-run
- python -m desk journal rotate --reason rules --dry-run
- python -m desk journal --include-archive
- python -m desk report --include-archive
