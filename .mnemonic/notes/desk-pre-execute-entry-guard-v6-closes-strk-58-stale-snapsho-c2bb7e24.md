---
title: >-
  Desk pre-execute entry guard v6 closes STRK #58 stale-snapshot gap; 283 desk
  tests pass
tags:
  - desk
  - entry-guard
  - journal-v6
  - handoff
lifecycle: permanent
createdAt: '2026-12-29T02:42:45.864Z'
updatedAt: '2026-12-31T00:45:02.735Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-28-strk-long-58-17-408-usdc-stop-out-on-126c4b20
    type: follows
  - id: desk-deterministic-entry-guard-fresh-1m-snapshot-and-entry-z-eb5c7436
    type: related-to
  - id: trade-review-2026-12-28-ltc-long-57-5-715-usdc-trail-exit-kn-d2a956f8
    type: related-to
  - id: trade-review-2026-12-29-dym-long-59-0-1869-usdc-desk-stale-k-2f7258d6
    type: related-to
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: trade-review-2026-12-30-trades-61-64-closed-overnight-v7-1-7-93fd8bb3
    type: related-to
  - id: trade-review-2026-12-30-trades-68-71-closed-v8-n-3-all-stop--c4ed9775
    type: related-to
memoryVersion: 1
---
# Desk pre-execute entry guard v6

`execute()` in `desk/orchestrator.py` now runs a fresh-snapshot pre-execute entry guard immediately before `forceenter` (journal rules v6, 2026-12-28). This closes the trade #58 gap where a long (>25 minute) multi-coin cycle aged the reviewed snapshot and price moved outside the entry zone after committee.

## Fix

- `execute()` accepts optional `entry_zone` and `targets`; `cycle()` passes the reviewed zone from `review.market` and the technician targets.
- After the risk, cooldown, already-open and submission checks, `_live_entry_check()` calls `_fresh_snapshot()` (one per-pair archive refresh if stale/missing) and shares `_entry_zone_values`, `_zone_drift` and `_target_r` with `review()`.
- Blocks return `submitted: false` with `guard_status` in `stale_snapshot`, `entry_zone_invalid`, `mark_outside_entry_zone` or `target_too_close`; the journal writes `risk/blocked` with `check: before_execute` and live mark/age/zone/target fields. The Desk card shows `Execution: BLOCKED - <reason>`.
- A successful execute records the live `market`, and `trade_context` merges it over the older review snapshot.
- Only coins actually about to execute pay the check, so cost does not grow with cycle length.
- Same working-tree change shipped the technician bare-string JSON repair and kept technician parse errors on the Desk journal card.
- Journal `CURRENT_RULES_VERSION = 6`; active v5 rows were rotated to `user_data/desk/archive/journal_0005_v5_20261227-20261228.jsonl` (1,109 lines), and `journal check --include-archive` passes.

## Tests and verification

- `.envScriptspython.exe -m pytest testsdesk -q` -> 283 passed.
- Added orchestrator tests for the drift block, one-refresh stale retry, still-stale block, target-under-1R block, no-zone freshness, cycle pre-execute block and live trade_context; updated journal v6 roundtrip and rotation tests.
- Docs updated: `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md` and `CHANGELOG.md`.
- Handoff zip `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` was rebuilt in place: 71 entries, 264,396 bytes, every entry matches the working tree, testzip passes, no secrets/journal/DB.
- Commit `89dd1bde0` on develop contains the pre-execute guard, technician JSON repair and docs.

## Follow-up

- Trade review #58 remains the evidence note; split the scorecard at v6 for the guard change.
