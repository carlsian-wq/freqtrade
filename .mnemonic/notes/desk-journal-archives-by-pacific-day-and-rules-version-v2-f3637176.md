---
title: Desk journal archives by Pacific day and rules version v2
tags:
  - freqtrade
  - desk
  - journal
  - archive
lifecycle: permanent
createdAt: '2026-12-24T04:22:37.037Z'
updatedAt: '2026-12-24T04:22:40.718Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
memoryVersion: 1
---
The freqtrade desk decision journal rotates completed Pacific days and older rules versions into user_data/desk/archive/. The live journal was not rotated on 2026-12-23 because cycle.lock was still inside the 90-minute stale window.

## Scheme

- Active file stays user_data/desk/journal.jsonl. Archives are sibling files named journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl.
- Threshold is 2,500 lines. Automatic rotation runs after a completed cycle and archives only finished prior Pacific days. The current Pacific day stays active. A rotation warning never fails a completed cycle.
- rules_version is the rules generation, not the epoch. Bump it for entry, exit, stop, risk, decision-rule, or major bug-fix changes. A row with no rules_version counts as v1.
- Current generation is v2: the BE lock slippage cushion and Trail armed label fix, cut at the bot restart 2026-12-23 18:58:57 PST (journal timestamps at or after 2026-12-24T02:58:57Z). Epoch-001 stays open; bug fixes do not reset the epoch.
- journal rotate --reason rules archives older-version rows, including rows from the current Pacific day. --dry-run writes nothing. Rotation refuses a live cycle.lock, never splits a JSONL line or a cycle, uses .journal.lock, temp files, SHA-256 and line-count checks, a recovery marker, and a one-time journal.pre-rotation.bak.
- Recent read(limit=N) already falls back into archives. Full history is journal --include-archive and journal check --include-archive. sync_closes dedupes against archived close rows. Trade reviews must read the archive directory, not only the active file.
- stop_events.jsonl stays unrotated until about 2 MB or 10,000 lines, and only with the bot stopped. desk-bot.log already uses the built-in 10 MB by 10 rotating handler.

## Live migration still pending

Code, tests (203 passed), docs, the trade-review skill, and desk-handoff-2026-12-13.zip were updated on 2026-12-23 about 20:21 PST. The live journal was left whole. cycle.lock held pid 14528 with no command line, written 20:01 PST, so it was a dead holder but not yet stale.

Before the first real rotation, stamp post-restart rows (timestamps at or after 2026-12-24T02:58:57Z) with rules_version 2. Rows written before the new append code have no version field, and a rules rotation would archive them too. Then run python -m desk journal rotate --reason rules --dry-run. A copy of the journal at about 20:13 PST planned one archive, journal_0001_v1_20261212-20261223.jsonl, for 3,253 pre-restart rows, leaving the post-restart v2 rows active. Apply only if that plan still matches, then journal check --include-archive.

## Commands

- python -m desk journal archives
- python -m desk journal check --include-archive
- python -m desk journal rotate --dry-run
- python -m desk journal rotate --reason rules --dry-run
- python -m desk journal --include-archive
- python -m desk report --include-archive
e
