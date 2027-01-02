---
title: >-
  Desk fix 2026-12-30: freshness guard closes UNI #68 stale-snapshot gap
  (journal v9; live mark beside fill open_rate; 293 desk tests pass)
tags:
  - freqtrade
  - desk
  - fix
  - freshness-guard
  - stale-snapshot
  - uni
  - journal-v9
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-31T01:55:50.566Z'
updatedAt: '2027-01-02T01:27:40.351Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-trades-68-71-closed-v8-n-3-all-stop--c4ed9775
    type: derives-from
  - id: desk-fix-2026-12-30-funding-aware-be-lock-journal-v8-fixes-s-c16e5ad1
    type: related-to
  - id: trade-review-2026-12-30-eth-short-72-7-8341-usdc-desk-stale--8f6124b2
    type: related-to
  - id: trade-review-2026-12-31-overnight-72-76-43-59-usdc-v8-origin-b6fe7714
    type: related-to
  - id: trade-review-2026-12-31-pump-short-78-28-07-usdc-0-569r-trai-00f651c6
    type: related-to
  - id: trade-review-2026-12-31-hype-short-77-19-64-usdc-0-590r-trai-c7efa434
    type: related-to
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: desk-fix-2027-01-01-technician-1r-first-target-25-key-backte-16b9f339
    type: related-to
memoryVersion: 1
---
# Desk fix 2026-12-30: freshness guard closes UNI #68 stale-snapshot gap (journal v9)

## What changed

- `desk/market.py`: `archive_age_min(last_open, now=None)` measures minutes since the last stored 1m bar **closed** (`open_time + 1 minute`, UTC, floored at 0). `snapshot()` now uses it instead of measuring from bar open. A freshly refreshed archive (which drops the forming minute) is ~0-1 minute old, so the 2-minute default has ~1 minute of headroom rather than false-stale at a minute boundary.
- `desk/config.py`: `max_snapshot_age_min` default and `DESK_MAX_SNAPSHOT_AGE_MIN` env fallback lowered from `10.0` to `2.0`.
- `desk/orchestrator.py`: existing `_fresh_snapshot()` path refreshes the coin once via `refresh_archive([pair], cycle_id)` on any `snapshot_problem()`, re-reads and fails closed. It runs before technician, after technician and immediately before `forceenter`. Blocks journal `skipped/stale_snapshot` in review or `risk/blocked` with `guard_status` + `check: before_execute` in execute. `journal_trade_context()` now validates and records the fill `open_rate` beside the live pre-execute `mark`, `archive_age_min`, `entry_zone` and `zone_drift`; the `execute` row already writes the live `market` next to the fill `result`. No live-ticker source added (bot `/pair_candles` was stale/empty when probed; archive refresh is the reliable path).
- `desk/journal.py`: `CURRENT_RULES_VERSION = 9` with a v9 note.

## Why

UNI #68 (cycle `eafd9db32238`) was reviewed at 22:16:48 UTC and executed at 22:19:18 UTC using a 9.3-minute-old snapshot: last stored bar 22:10 (close 4.9000), `archive_age_min` 9.3 under the old 10-minute limit. The 22:11 1m bar spiked high 4.9657 / close 4.9463, so the fill was 4.9497, 1.01% above the planned zone [4.85, 4.90]. Lowering the default to 2 minutes and measuring from bar close makes the stale snapshot trigger a refresh before technician/execute; a still-stale or out-of-zone result fails closed.

## Journal / epoch state

- Rotation at 2026-12-30 17:53 PST archived 153 v8 rows to `user_data/desk/archive/journal_0008_v8_20261230-20261230.jsonl` (157,856 bytes, sha256 `1DEB2BE5FDF4556F8EBA09D223B0FA6EE126C5B0F3EAEEBDA7E7B882E7633C5B`); active journal 0 lines; next cycle writes v9.
- `journal check --include-archive`: OK, 8,767 lines total (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846; v7 623; v8 153).
- Epoch 001 v8 card archived to `user_data/desk/epochs/archive/epoch-001-v8.md`: n=3 (#69-#71), net -65.89 USDC, PF 0.000, win 0.0%, avg net R -1.061R, max DD 3.184R. #72 (ETH short) and #73 (ENA short) opened under v8 and were open at rotation, so they are v8-origin and excluded from v9. New `user_data/desk/epochs/epoch-001.md` is Epoch 001 v9 (opened 2026-12-30 PST, count reset n=0, same fixed thresholds).

## Verification / operation

- `\.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 293 passed. New tests cover bar-close age, 2.0 config default, UNI #68 9.3m snapshot veto after one refresh under 2m, committee prompt max 2m, and trade_context/execute recording live mark + fill `open_rate`.
- Docs updated: `STARTUP.md`, `FT-OPERATIONS.md` (+ `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`; handoff zip `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` rebuilt (71 entries, testzip OK).
- No bot restart needed: guard code runs in the external desk brain each cycle. The running dry-run Freqtrade bot was not restarted; open v8 trades #72/#73 keep the already-loaded v8 funding-aware BE lock. Next cycle `cycle/start` should show `max_snapshot_age_min: 2.0` and rows `rules_version: 9`.
