---
title: >-
  Desk fix 2027-01-01: manual cycle setup briefs show pair/side and pre-entry
  drops say SKIPPED
tags:
  - freqtrade
  - desk
  - fix
  - report
  - cycle-output
  - format-brief
lifecycle: permanent
createdAt: '2027-01-02T02:32:56.551Z'
updatedAt: '2027-01-02T02:33:12.449Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-fix-2027-01-01-technician-1r-first-target-25-key-backte-16b9f339
    type: related-to
  - id: journal-dashboard-shows-skipped-at-pre-fade-for-the-already--42273529
    type: related-to
  - id: desk-deterministic-entry-guard-fresh-1m-snapshot-and-entry-z-eb5c7436
    type: related-to
memoryVersion: 1
---
# Desk fix 2027-01-01: manual cycle setup briefs show pair/side and pre-entry drops say SKIPPED

**When:** 2027-01-01 18:30 PST
**Commit:** `80172adef` on `origin/develop`

## Symptom

Manual `desk cycle --watchlist --refresh --submit` ending output printed `?  ?` as the first line of every `--- setup N of N ---` block instead of the asset pair and direction. Pre-entry guard drops (first target below 1R, stop under 0.25 ATR) were also labeled `Decision: DROPPED at backtest (...)` with `Backtest: not run`.

## Root cause

`Orchestrator.review()` early-return veto dicts (already open, stale snapshot, side slots full, entry-zone/stop/target/mark-through-stop guards, backtester/sentiment/committee failures) did not include `pair` or `side`, and post-technician drops/backtest drops omitted `technician`. `format_brief()` only read `technician` or `review` keys, so `pair`/`side` fell back to `?`. Also `format_brief()` labeled any `drop_reason` as `DROPPED at backtest`, even when `stage == "pre_entry"`.

## Fix

- `desk/orchestrator.py`: every `review()` return now includes `pair` and the traded `side` (the faded side after a fade); post-technician returns include `technician` and collected `backtest`/`sentiment`/`market` fields where reached.
- `desk/report.py`: `format_brief()` prefers `review["pair"]`/`review["side"]` with the technician fields as fallback; pre-entry `drop_reason` renders `Decision: SKIPPED at pre-entry - <reason>`; backtester drops keep `Decision: DROPPED at backtest (...)`; pre-entry skips omit the empty `Backtest: not run` line.
- Tests in `tests/desk/test_report.py` (`test_format_brief_pre_entry_drop_shows_pair_side_and_stage`, `test_format_brief_backtest_drop_shows_pair_side`) and `tests/desk/test_orchestrator.py` (`test_cycle_pre_entry_drop_result_carries_pair_and_side` plus pair/side/technician assertions in existing guard/error tests).
- Docs: `CHANGELOG.md` entry 2027-01-01 18:30 PST; `FT-OPERATIONS.md` unchanged (no CLI flag, path or port change). Handoff zip `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` refreshed in place (71 entries, 288,308 bytes, every entry byte-matches the working tree and testzip OK).

## Verification

- `pytest tests/desk -q` -> 301 passed (2 warnings).
- Expected output: header `DOGE/USDC:USDC  LONG`; pre-entry drop `Decision: SKIPPED at pre-entry - first target 0.705 is 0.56R from entry (...), below 1R`; backtest drop `Decision: DROPPED at backtest (Monte Carlo P(profit) 51% is below 60%)` with the backtest metrics line.
- No bot restart and no journal rules bump; the next manual or scheduled desk cycle loads the new code in a fresh process.
