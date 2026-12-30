---
title: >-
  Desk fix 2026-12-29: BE lock slippage cushion widened to 0.15%, journal v7,
  Epoch 001 v7 reset
tags:
  - desk
  - be-lock
  - journal-v7
  - epoch
  - handoff
lifecycle: permanent
createdAt: '2026-12-30T04:29:07.686Z'
updatedAt: '2026-12-30T22:23:48.259Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: follows
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
  - id: trade-review-2026-12-30-trades-61-64-closed-overnight-v7-1-7-93fd8bb3
    type: related-to
  - id: trade-review-2026-12-30-xpl-short-66-23-22-usdc-0-710r-net-t-aabd3485
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: trade-review-2026-12-30-zec-short-67-29-23-usdc-desk-max-los-5f92b025
    type: related-to
memoryVersion: 1
---
# Desk fix 2026-12-29: BE lock slippage cushion 0.15%, journal v7, Epoch 001 v7

Following the HYPE #60 review, `be_slippage_buffer` in `user_data/strategies/DeskStrategy.py` was widened from 0.0005 (0.05%) to 0.0015 (0.15%) to cover observed stop-market overshoot. Journal rules generation bumped to v7, all 846 active v6 rows archived, and Epoch 001 v7 started with a reset count.

## Fix

- `be_slippage_buffer = 0.0015`; the 0.5R BE lock is now `entry * (1 +/- (round_trip_fee 0.0009 + 0.0015)) = entry * (1 +/- 0.0024)`. The 0.5R excursion cap `0.5 * stop - 1e-5` is unchanged; strategy comment and STARTUP.md updated.
- Evidence: HYPE #60 long (65.014 entry, initial stop 1%, peak 0.5507R) armed its BE lock at 65.1050196 (old 0.0014 lock) and exited 65.057 (0.0738% through the lock), net -0.1666 USDC. With the 0.15% cushion the same 0.0738% overshoot fills above fee parity; regression test added.
- `desk/journal.py`: `CURRENT_RULES_VERSION = 7`, `RULES_VERSION_NOTES[7]` = "BE lock slippage cushion widened from 0.05% to 0.15% (2026-12-29, HYPE #60 stop-overshoot follow-up)".

## Journal and epoch

- Dry-run and live rotation at 2026-12-29 20:27 PST (`python -m desk journal rotate --reason rules`) archived 846 v6 rows (2026-12-28..2026-12-29 Pacific) as `user_data/desk/archive/journal_0006_v6_20261228-20261229.jsonl` (1,020,423 bytes, sha256 88538e4bad49d4b81efd84e0c5bd701790dcd7167588bc80bf8b80490d887721). Active journal is 0 lines; the next cycle stamps v7 rows. `journal check --include-archive` OK: 7,991 lines (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846). Next archive sequence is 0007.
- Epoch 001 v6 card moved to `user_data/desk/epochs/archive/epoch-001-v6.md` and marked ARCHIVED. New active card `user_data/desk/epochs/epoch-001.md` is Epoch 001 v7, Opened 2026-12-29 PST, count reset to n=0 after the knob change, review at n=100 valid closed round trips (or 6 weeks), same fixed PF/expectancy thresholds. The v6 card sample closed at n=59 valid round trips since 2026-12-19: net -99.73 USDC, PF 0.736, win rate 52.5%, avg net R +0.109R.
- Superseded cards now live under `user_data/desk/epochs/archive/`; FT-OPERATIONS, STARTUP, HANDOFF-NEW-OPERATOR and the desk-trade-analysis skill point at both paths.

## Tests, docs, zip, commit

- `pytest tests/desk -q` -> 284 passed (was 283; added `test_be_lock_absorbs_hype_60_stop_overshoot`; updated BE lock expectations and journal v7 roundtrip/rotation tests).
- Docs updated: `CHANGELOG.md` (2026-12-29 20:28 PST entry), `FT-OPERATIONS.md` + regenerated `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place: 71 entries, 266,405 bytes, testzip OK, every entry matches the working tree; 10 changed entries (strategy, journal code/tests, docs, skill). No secrets, journal, archive, or trade DB.
- Commit `0e1fbf433` on develop: "desk: widen BE lock slippage cushion to 0.15% (journal v7)" (9 tracked files; DeskStrategy.py, journal and epoch cards are gitignored local files included in the zip).
- The running freqtrade bot on port 8080 was NOT restarted; restart `.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy` to load the 0.15% buffer before the next BE lock arms.
