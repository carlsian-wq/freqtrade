---
title: >-
  Desk fix 2027-01-01: technician >=1R first target, 25-key backtester contract,
  journal v10 / Epoch 001 v10
tags:
  - freqtrade
  - desk
  - fix
  - technician
  - backtester
  - journal-v10
  - epoch-001
  - google
lifecycle: permanent
createdAt: '2027-01-02T01:27:35.805Z'
updatedAt: '2027-01-02T17:36:27.763Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
  - id: desk-agent-check-google-profile-assignments-and-rate-limit-f-b156efec
    type: related-to
  - id: desk-fix-2027-01-01-manual-cycle-setup-briefs-show-pair-side-81004e6c
    type: related-to
  - id: trade-review-2027-01-02-05-19-pst-overnight-ada-long-85-1-94-89a11ed0
    type: related-to
  - id: trade-review-2027-01-02-09-35-pst-sol-long-86-1-82-usdc-be-l-ed31a2fd
    type: related-to
memoryVersion: 1
---
# Desk fix 2027-01-01: technician >=1R first target, fail-closed 25-key backtester contract, journal v10 and Epoch 001 v10

## What changed

- **Technician prompt** (`.opencode/agents/desk-technician.md`): `targets[0]` must pay at least 1R from the entry-zone midpoint (target distance >= `stop_distance` x midpoint). If no realistic 1R target exists, return `valid: false`. Because fade mirrors only `targets[0]`, a sub-1R first target is rejected even when a later target is further. Also forbids repository/code tools (`glob`, `grep`, `read`, `shell`, `execute`).
- **Backtester prompt** (`.opencode/agents/desk-backtester.md`): reply must carry the full 25-key `desk backtest` JSON verbatim with nested `basket`, `trades_per_pair`, `primary`, `walk_forward` and `monte_carlo` shapes; forbids `read`/`glob`/`grep` repo inspection. Zero-trade / too-few-trade runs may omit `trades_per_pair`, `primary_share` and `primary`, and `monte_carlo` may contain only `iterations` and `verdict`.
- **Orchestrator** (`desk/orchestrator.py`): new `BACKTEST_ALWAYS_KEYS` (22), `BACKTEST_TRADE_KEYS` (3), `BACKTEST_REQUIRED_KEYS` (25) and `Orchestrator.backtest_contract_problem()`. Validates required keys (trade keys only when `trades > 0`), pair/side identity, non-empty strings, numeric metric types, boolean `low_sample`, basket list including the pair, per-pair counts, `primary` fields, walk-forward keys/windows/numbers, and Monte Carlo keys/blocks/numbers. Wired into `review()` right after the backtester error response and before low-sample/metric gates; a failure journals `stage="backtest"`, `status="error"` with the problem and raw reply, and returns a `backtester`-stage veto.
- **Trigger**: the 2027-01-01 Google profile cycle had 4/6 technicians fade into `skipped/target_too_close` and 2/6 backtester replies dropped 9 metadata fields (16-key trimmed output) while passing metric gates; a Google technician also made extra `glob`/`grep` calls. NVIDIA baseline had 147/147 full 25-key replies.
- **Journal v10** (`desk/journal.py`): `CURRENT_RULES_VERSION = 10` with a `RULES_VERSION_NOTES[10]` entry. Docs updated: `FT-OPERATIONS.md` + regenerated `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`. `tests/desk/test_journal.py` asserts 10 and adds `test_rules_rotation_to_v10_archives_v9_rows_and_keeps_v10`.
- **Rotation / epoch**: `\.\venv\Scripts\python.exe -m desk journal rotate --reason rules` (after the 17:10 PST scheduled NVIDIA cycle released `cycle.lock`) archived 1,960 v9 rows (UTC 2026-12-31T02:01:14Z..2027-01-02T01:25:36Z; Pacific 2026-12-30..2027-01-01) to `user_data/desk/archive/journal_0009_v9_20261230-20270101.jsonl` (2,054,528 bytes); active `user_data/desk/journal.jsonl` is 0 lines. `desk journal check --include-archive` OK. Archived `epoch-001.md` to `user_data/desk/epochs/archive/epoch-001-v9.md`; new `user_data/desk/epochs/epoch-001.md` is Epoch 001 v10, opened 2027-01-01 PST, count reset n=0, same fixed thresholds (review at n=100 valid closed round trips or 6 weeks).
- **v9 sample stats at close**: n=11 valid closed round trips #74-#84: net +84.56 USDC, PF 5.159, win rate 81.8% (9/11), avg net R +0.442R, max drawdown 1.460R; no v9-origin trades open at rotation.
- **Handoff zip**: `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` rebuilt in place (71 `desk-handoff/` entries), verified every entry matches the working tree bytes and `testzip()` passes; no secrets, journal, archive or trade DB entries.
- **Commits**: `9575a6cb6` (technician >=1R prompt + backtester contract) and `f5d30e7fe` (journal v10 bump, rotation, Epoch 001 v10); both pushed to `origin/develop`.

## Verification

- `pytest tests/desk -q` -> 298 passed (1 warning).
- Google validation rerun with profile applied (`desk agent-check --google --apply`; cycle `d31b248f6428`, 2027-01-02T00:57:32Z..01:05:45Z, 494.7s incl. 91s refresh and 5 backtests, 18 requests, 0 retries/errors): TRUMP skipped `stale_snapshot`; APT/DOGE/TAO/WLD/UNI technicians valid with first-target R 1.184/1.151/1.001/1.060/1.071 and zero tool calls; 5/5 backtests returned full 25-key shape matching pair/side with no contract errors; DOGE/TAO/WLD/UNI vetoed by PF/Sharpe/MC gates; APT advanced through sentiment/committee and was vetoed by committee (prob_ruin 59.45%, negative sentiment); 0 agreed/submitted. Live agent files restored with `desk agent-check --nvidia --apply` (live agents remain on NVIDIA models).
- Next scheduled cycle writes `rules_version: 10` rows to the active journal.

## Files

`.opencode/agents/desk-technician.md`, `.opencode/agents/desk-backtester.md`, `desk/orchestrator.py`, `desk/journal.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`
