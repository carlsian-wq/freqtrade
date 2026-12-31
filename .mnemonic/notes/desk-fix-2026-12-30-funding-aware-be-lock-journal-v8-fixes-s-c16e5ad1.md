---
title: >-
  Desk fix 2026-12-30: funding-aware BE lock (journal v8) fixes SUPER #65
  negative fee_be_lock exit; engine restarted
tags:
  - freqtrade
  - desk
  - be-lock
  - funding
  - journal-v8
  - epoch-001
  - handoff
  - trade-review
lifecycle: permanent
createdAt: '2026-12-30T22:51:32.135Z'
updatedAt: '2026-12-31T01:55:51.747Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: follows
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: trade-review-2026-12-30-trades-68-71-closed-v8-n-3-all-stop--c4ed9775
    type: related-to
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
memoryVersion: 1
---
# Desk fix 2026-12-30: funding-aware BE lock (journal v8), engine restarted

## Outcome

- **SUPER #65 (short, cycle `5a8a1956bde3`, fd=1, tag `sl=0.0570`, 3x)** opened 2026-12-30 13:30:15 UTC at 0.1012 for 7,340 SUPER and closed 22:38:47 UTC at 0.10099 for **-1.82303809 USDC** (`-0.0431R` net, `+0.0364R` gross, exit_reason `trailing_stop_loss`). Peak was 0.5636R (min_rate 0.097949).
- The 0.5R `be_lock` armed at 21:12:05 UTC at 0.10095712 = entry minus 0.09% round-trip fees and 0.15% cushion, but the short had already paid about -2.53 USDC funding by then and finished with `funding_fees = -2.6966045213813823` across nine hourly negative-rate settlements. Funding cost exceeded the cushion, so the lock guaranteed a negative net result despite positive gross/fee PnL.
- This was confirmed as a **logic gap**, not a funding or fee bug: Freqtrade's negative `funding_fees` is a cost for both longs and shorts. The stop fill overshoot (requested 0.10095, filled 0.10099, 0.0396%) was inside the 0.15% cushion.

## Fix (rules v8)

- `user_data/strategies/DeskStrategy.py` (gitignored):
  - Added `funding_distance(trade)` returning `-funding_fees / amount` only when cumulative `funding_fees < 0` and `amount > 0`. Positive funding rebates never loosen the lock; missing/bad fields return 0.
  - `be_lock_price(entry, stop, is_short, funding_per_unit)` adds that per-unit distance to `(round_trip_fee + be_slippage_buffer) * entry` and caps the total distance at `(be_lock_r * stop - 1e-5) * entry`. Short stop moves lower, long stop higher.
  - `managed_stop_price()` passes funding distance for both sides.
  - New `stop_events.jsonl` rows record `funding_fees`.
- On #65 the v8 lock would have been **0.10061250** at arm time (funding -2.5295) and **0.10058974** at final funding -2.6966, keeping roughly +1.11 USDC (the 0.15% cushion) before slippage instead of about -1.53 USDC.

## Journal / epoch / tests / docs

- `desk/journal.py`: `CURRENT_RULES_VERSION = 8` with v8 note in `RULES_VERSION_NOTES`.
- Journal rotation at 2026-12-30 14:43 PST archived 623 v7 rows to `user_data/desk/archive/journal_0007_v7_20261229-20261230.jsonl` (669,322 bytes, sha256 `9e6d9a1337b596f6266b452c5a2dd0b1ff8b16c3eb3cf1420bd87bd6849a985f`). Active journal had 0 lines immediately after rotation; next cycle writes v8 rows.
- `journal check --include-archive` OK: 8,614 lines total (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846; v7 623).
- Epoch 001 v7 card archived to `user_data/desk/epochs/archive/epoch-001-v7.md` (status ARCHIVED). Active `user_data/desk/epochs/epoch-001.md` is **Epoch 001 v8**, opened 2026-12-30 PST with reset count n=0 and the same fixed PF/expectancy thresholds.
- v7 sample baseline (trades #61-#67, n=7): net **-6.05 USDC**, **PF 0.620**, win rate 57.1% (4/7), avg net R **-0.079R**, max drawdown **1.394R**. UNI #68 opened under v7 and was still open at rotation; excluded from v8 count.
- Tests: added SUPER #65 short regression, long funding-cost, funding-rebate-ignored, and funding-capped-inside-0.5R tests in `tests/desk/test_strategy.py`; updated v8 expectations and rotation test in `tests/desk/test_journal.py`. `pytest tests/desk -q` -> **288 passed** initially, then **290 passed** after the follow-up tests below.
- Docs updated: `STARTUP.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, and `CHANGELOG.md` (2026-12-30 14:44 PST entry).
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place: 71 entries, `desk-handoff/` layout, all entries verified against working tree, `testzip()` clean.

- Follow-up 2026-12-30 15:06 PST: a parallel desk recommended keeping the stop tightening as funding builds (never past 0.5R from entry) and saving funding paid on every breakeven stop record. Both properties were already in v8; added regression tests `test_be_lock_tightens_as_funding_builds_and_caps_at_half_r` and `test_be_lock_event_records_funding_paid_and_tighter_stop` (290 passed), clarified docs, and rebuilt the handoff zip (sha256 `42c21b6236e41548409d914a226fd25306828f6af6d06d5ceae0a745498598b8`). UNI #68 armed its v8 `be_lock` at 22:58:06 UTC with `stop: 4.93782072`, `prev_stop: 5.09175639`, `event: "be_lock"`, `funding_fees: 0.0`.

## Engine state / operating notes

- The operator **restarted the desk engine** after the fix so the running bot should now load v8 `funding_distance()` / funding-aware `be_lock_price()`.
- Open UNI #68 (short, opened 22:19:18 UTC at 4.9497) had peak ~0.46R and initial stop 5.0917 at last check, below the 0.5R arm point, so its initial stop is unchanged on restart.
- Caution for future restarts: if a trade has funding-eroded cushion and its funding-aware stop is already beyond the current mark, reloading the strategy can trigger an immediate stop-out.
- Separate observation, not the cause of #65: bot logs showed Hyperliquid OHLCV websocket drops (`NetworkError ... closing code 1000`), `Outdated history for pair SUPER/USDC:USDC`, and REST fallback. Upstream Freqtrade core was not modified.
- Pre-existing uncommitted edits in `.opencode/agents/desk-committee.md` and `.opencode/agents/desk-technician.md` were left untouched.
