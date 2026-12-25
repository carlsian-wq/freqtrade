---
title: >-
  Desk cycle concurrency and Hyperliquid 429s: cycle lock, backtest retry,
  honest errors
tags:
  - freqtrade
  - desk
  - rate-limit
  - hyperliquid
  - cycle-lock
  - backtest
lifecycle: permanent
createdAt: '2026-12-20T23:28:47.454Z'
updatedAt: '2026-12-25T18:48:11.874Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: desk-agent-timeout-overlap-shared-opencode-service-keeps-gen-78fe9359
    type: related-to
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
  - id: target-guard-measures-reward-in-the-traded-direction-not-abs-35b8a061
    type: related-to
  - id: desk-cycle-scheduled-task-on-bot-house-and-why-non-elevated--ae618f64
    type: related-to
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: desk-archive-watch-refreshes-a-coin-when-a-desk-trade-closes-ff0936e4
    type: related-to
memoryVersion: 1
---
# Desk cycle concurrency and Hyperliquid 429s (2026-12-20)

**Symptom:** backtests died with `POST https://api.hyperliquid.xyz/info 429 Too Many Requests` (RateLimitExceeded on reload_markets), and the journal recorded them as `dropped - only 0 trades, below the 30-trade bar`, hiding the real cause.

**Root cause:** two desk cycle processes ran at once for ~9 minutes - `14ee706b222b` (scheduled Sunday-afternoon window) and `8790a3e8a6c4` (manual run). Nothing in `desk/` prevented it, so both scanned 42 pairs, refreshed the archive and ran backtests against the same Hyperliquid IP. The /info limit is per IP and shared with the bot.

**Fix (commit `81bf3291b`, pushed to origin/develop):**

- `desk/orchestrator.py`: `cycle()` takes an exclusive `user_data/desk/cycle.lock` (O_EXCL, pid + timestamp) and runs the body as `_cycle()`. A second cycle journals `cycle/skipped` and returns. A lock older than `CYCLE_LOCK_STALE_SEC` (90 min) is a crashed run and is replaced.
- `desk/backtest.py`: the freqtrade subprocess retries up to 3 times when the failure tail looks rate-limited (`_rate_limited`: 429 / rate limit / too many requests), waiting 30s then 90s.
- `desk/__main__.py`: `desk backtest` prints `{"error": "..."}` (exit 1) instead of a traceback.
- `desk/orchestrator.py` `review()`: a backtest with an `error` key journals `backtest/error` and vetoes at the backtester stage - no more 0-trade drops for failed runs.
- `.opencode/agents/desk-backtester.md`: pass a printed error object through verbatim.

**Same commit, other cleanups:** `MIN_TARGET_R = 1.0` guard in `review()` (first target must pay at least 1R from the entry reference, else `skipped/target_too_close`); committee brief rules (quote only the stated walk-forward verdict, compare drawdown to the equity envelope, at most 3 short reasons so the JSON is never truncated); quoted ticker in the Google News query; `--nvidia` technician/committee on `nemotron-3.5-super-vl-120b-a12b`.

**How to verify:** start a second `desk cycle` while one runs - it exits at once with `cycle/skipped (another desk cycle is running)`; a 429 backtest now shows `backtest/error` with the Hyperliquid detail. 156 desk tests pass.
