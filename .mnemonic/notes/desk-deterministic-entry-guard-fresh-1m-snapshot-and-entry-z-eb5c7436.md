---
title: >-
  Desk deterministic entry guard: fresh 1m snapshot and entry-zone drift
  (journal rules v5)
tags:
  - freqtrade
  - desk
  - entry-guard
  - entry-zone
  - snapshot
  - journal
lifecycle: permanent
createdAt: '2026-12-27T15:22:16.828Z'
updatedAt: '2027-01-02T02:33:12.449Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-27-kaito-long-50-0-1377-usdc-be-lock-ex-e84666cb
    type: derives-from
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: desk-fixes-2026-12-27-backtest-guardrail-funding-pagination--13c6d541
    type: follows
  - id: trade-review-2026-12-27-strk-long-51-and-super-long-52-23-97-f3d90634
    type: related-to
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
  - id: desk-fix-2027-01-01-manual-cycle-setup-briefs-show-pair-side-81004e6c
    type: related-to
memoryVersion: 1
---
The desk review now rejects stale 1m snapshots and marks far outside the technician entry zone before any backtest/committee/submit decision. Implemented 2026-12-27 in commit b600f6a1a on origin/develop; journal rules bumped to v5. Trigger was KAITO trade 50 (stale ~19m snapshot, market fill 0.78% above the planned zone).

## Guard behavior

- Config (desk/config.py): max_snapshot_age_min default 10.0 (DESK_MAX_SNAPSHOT_AGE_MIN), max_entry_zone_drift default 0.005 = 0.5% (DESK_MAX_ENTRY_ZONE_DRIFT). Both recorded in cycle/start.
- Freshness check runs before the technician (review) and again after the technician/fade/side-slot checks. Missing/error snapshot, missing age_min, or age > max_snapshot_age_min triggers one per-pair refresh_archive; if still unusable the review returns veto at stage pre_entry and journals stage=skipped status=stale_snapshot with check=before_technician|after_technician, archive_age_min, mark.
- After the technician, entry_zone must be a valid two-value positive range (status=entry_zone_invalid), and snapshot last/mark must be inside the zone or within max_entry_zone_drift of the nearest edge measured from that edge (status=mark_outside_entry_zone with mark, zone, drift, drift_direction, max_entry_zone_drift, archive_age_min).
- Passing setups carry market = {mark, archive_age_min, entry_zone, zone_drift} into the committee prompt Market check line, committee journal payload, review return, and trade_context top-level fields.
- desk/market.py has format_snapshot(snap, hours=24); snapshot_text delegates to it. Missing age renders as unknown; the same dict is used for the technician prompt and guard.
- desk/report.py marks skipped rows with skip_status so stale_snapshot/entry_zone_invalid/mark_outside_entry_zone show SKIPPED at pre-entry even if no technician ran. already_open keeps pre-fade wording.
- Tests: tests/desk/test_orchestrator.py covers stale reject/refresh, missing age fail-closed, post-technician staleness, zone misses/tolerance, invalid/missing zones, committee prompt/journal/trade_context market fields, cycle knobs; tests/desk/test_market.py covers formatting; tests/desk/test_journal.py covers v5 rotation to journal_0001 v4 test fixture. Full suite 272 passed.
- Journal rotation: 25 active v4 rows archived to user_data/desk/archive/journal_0004_v4_20261227-20261227.jsonl (sha256 f09ced136d7140347f7d9ab8a7856ab4c833dcee82a597ef7f5b6dfa63e9c422), active empty, check --include-archive OK 6,036 lines. Next cycle writes rules_version 5.
- Docs updated: FT-OPERATIONS.md/.html, STARTUP.md, HANDOFF-NEW-OPERATOR.md, .opencode/agents/desk-committee.md, .opencode/skills/desk-trade-analysis/SKILL.md, CHANGELOG.md, and handoff zip desk-handoff-2026-12-13.zip (71 entries).

## Operate

- Verify: .\venv\Scripts\python.exe -m pytest tests\desk -q; .\venv\Scripts\python.exe -m desk journal check --include-archive.
- The scheduled desk cycle runs the changed Python code in a fresh process; restart any long-running desk process only if it was started before the edit. No Freqtrade bot restart is required for the brain guard.
