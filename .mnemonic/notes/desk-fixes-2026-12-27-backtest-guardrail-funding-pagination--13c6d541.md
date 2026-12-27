---
title: >-
  Desk fixes 2026-12-27: backtest guardrail, funding pagination, scout JSON
  repair, journal v4
tags:
  - freqtrade
  - desk
  - backtest
  - funding
  - orchestrator
  - journal
  - fix
lifecycle: permanent
createdAt: '2026-12-27T14:32:43.806Z'
updatedAt: '2026-12-27T14:32:58.136Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: trade-review-2026-12-27-05-46-pst-overnight-trades-45-49-net-324e2ed9
    type: derives-from
  - id: desk-fix-2026-12-23-be-lock-slippage-cushion-and-trail-armed-547fdc49
    type: related-to
memoryVersion: 1
---
# Desk fixes 2026-12-27: backtest guardrail, funding pagination, scout JSON repair, journal v4

Implemented and pushed in two commits on origin/develop: 7113cc694 (guardrail, funding history, scout JSON repair) and a61969331 (journal rules v4 + archive rotation + docs + handoff zip rebuild). All 256 tests in tests/desk pass.

## Decisions / fixes

- Committee backtest gate: desk/orchestrator.py backtest_drop_reason runs deterministically after the 30-trade check and before sentiment/committee. Drops when profit_factor < 1.0, sharpe <= 0, either field missing (fail closed), walk_forward.verdict == "fragile" when present, or monte_carlo.prob_positive < 0.6 when present. Drops are journaled at stage backtest status dropped with reason, backtest and gate values. Motivation: trade 46 (UNI short) was agreed with PF 0.737 / Sharpe -11.59 because the old committee prompt had no PF/Sharpe floor. Committee prompt (.opencode/agents/desk-committee.md) lists the same veto floor.
- Backtester JSON contract: .opencode/agents/desk-backtester.md now requires copying every deterministic field and nested key including funding, basket, trades_per_pair, primary, walk_forward (windows) and monte_carlo (return/drawdown); previously the agent contract stripped those, leaving most journaled backtests without MC/WF/funding evidence.
- Funding history: desk/backtest.py _fetch_funding paginates Hyperliquid fundingHistory with startTime = last_ms + 1 across the 500-row API cap (FUNDING_PAGE_LIMIT 500, MAX_FUNDING_PAGES 100), floors millisecond timestamps to the hour and dedupes keep-last._fill_funding also floors incoming dates before reindexing. Root cause: 500-row page cap plus millisecond jitter versus exact-hour reindex caused most cache rows to fall back to DEFAULT_FUNDING_RATE 0.0000125. Rebuilt all 43 user_data/data/hyperliquid/futures/*-1h-funding_rate.parquet caches; verified clean hours/no duplicates; WLD now has 1,120 non-default hourly rates (was 5), DYM 126 (was 0).
- Scout JSON: desk/orchestrator.py parse_json tries strict decoding first, then one deterministic_repair_json_text fallback: insert missing commas before quoted keys, insert missing } before , {"key":, strip trailing commas. Both captured malformed scout outputs parse to all 6 candidates: cycle bccc27b7a0c1 (missing commas; SUPER, ONDO, XPL, ENA, STRK, XLM) and cycle c099dec1ce29 (missing closing brace before next candidate plus TAO "inversion" key typo; DYM, TAO, ARB, UNI, NEAR, IOTA). .opencode/agents/desk-scout.md now reminds about commas, closing braces and exact invalidation key.
- Journal v4: desk/journal.py CURRENT_RULES_VERSION = 4; RULES_VERSION_NOTES has a v4 entry. Rotated all 1,514 v3 rows at 2026-12-27 06:31 PST to user_data/desk/archive/journal_0003_v3_20261225-20261227.jsonl (1,514 lines, 1,468,439 bytes, sha256 3eb022110041100dcef4dc70f5740fc9f567ba007e6b56becbfdedddd426fa22); active journal.jsonl is 0 lines/0 bytes. journal check --include-archive OK: 6,011 lines (v1 3,253, v2 1,244, v3 1,514). See related journal archives note.
- Docs updated: FT-OPERATIONS.md + regenerated FT-OPERATIONS.html, STARTUP.md, HANDOFF-NEW-OPERATOR.md, .opencode/skills/desk-trade-analysis/SKILL.md, CHANGELOG.md, tests/desk/test_journal.py. Rebuilt C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip in place (70 entries, desk-handoff/ prefix, every entry matches working tree, no secrets/journal DB).

## Tests / verify

- python -m pytest tests/desk -q -> 256 passed, 1 warning (existing FastAPI telemetry deprecation).
- python -m desk journal rotate --reason rules --dry-run -> planned journal_0003_v3_20261225-20261227.jsonl, 1,514 lines, active 0.
- python -m desk journal check --include-archive -> OK, active empty, three archives.
- No freqtrade bot restart required; the next desk cycle stamps rules_version 4.
