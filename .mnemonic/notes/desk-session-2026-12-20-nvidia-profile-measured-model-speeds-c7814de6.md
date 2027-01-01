---
title: >-
  Desk session 2026-12-20: --nvidia profile, measured model speeds, dashboard
  theming, stop-noise guard
tags:
  - freqtrade
  - desk
  - nvidia
  - benchmarks
  - dashboard
  - risk-guard
lifecycle: permanent
createdAt: '2026-12-20T18:54:41.716Z'
updatedAt: '2027-01-01T23:48:43.026Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: desk-agent-timeout-overlap-shared-opencode-service-keeps-gen-78fe9359
    type: related-to
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
  - id: dashboard-open-trades-trail-armed-and-fee-be-lock-read-store-87a0ebd1
    type: related-to
  - id: backtester-on-nemotron-3-5-lightning-executor-on-nano-omni-bafc951d
    type: related-to
  - id: desk-agent-check-google-profile-assignments-and-rate-limit-f-b156efec
    type: related-to
memoryVersion: 1
---
# Desk session 2026-12-20: nvidia profile, benchmarks, dashboard, stop guard

All in `C:\Users\c_sia\Documents\GitHub\freqtrade`. Committed as `d6b63f5f9` and pushed to `origin/develop` (the slot pre-check went in a separate earlier commit `c8cfedbeb`). 143 desk tests pass.

## agent-check --nvidia profile

- `desk/agent_health.py` `PROFILES["nvidia"]` assigns every desk agent an NVIDIA NIM free model: scout `nvidia/poolside/laguna-xs-2.1`, technician `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, backtester `nvidia/thinkingmachines/inkling-2-mini`, sentiment `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`, committee `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`, executor `nvidia/minimaxai/minimax-m3.1-flash`.
- CLI: `--nvidia` joins the mutually exclusive `--subscribed/--openfree/--nvidia/--mixmodel` group; `--apply` writes the agent files and journals an agent_health entry.
- `nvidia/nvidia/nemotron-3-ultra-550b-a55b` fails every call with "DEGRADED function cannot be invoked" (provider-side) and was removed from the profile.

## Measured NVIDIA speeds (real technician prompt, APT short snapshot)

| Model | Time |
| --- | --- |
| nemotron-3-nano-omni-30b-a3b-reasoning | 49s |
| nemotron-3.5-super-vl-120b-a12b | 92s |
| nemotron-3.5-lightning-30b-a3b | 227s |
| thinkingmachines/inkling-2-small | 397s |

- Method: `AgentRunner` (archived session, 300s cap) with the same prompt `review()` sends; one run per model, so speed ranks well but quality is unproven (nano-omni once returned a 0.33% stop).
- Live nano-omni sessions: 9 runs, mean 28s (technician 30-49s, committee 13-24s) - by far the fastest desk model (Grok 94s mean, Gemma 198s, inkling 397s).
- Per-attempt timings live in `C:\Users\c_sia\.local\share\opencode\opencode.db`, table `session_v2` (`time_created`, `time_busy`, `time_idle`, `model`, `tokens_output`, `cost`). The `[desk] ... ok in Xs` stderr lines are not persisted.
- Reasoning variants (`#medium/#high/#max`) mean more reasoning tokens, i.e. slower, not faster.

## Dashboard readability

- `.streamlit/config.toml`: `[theme] base = "dark"`, `baseFontSize = 20`. The old CSS in `dashboard.py` clamped the body to 14px; it was removed (only a dataframe font rule stays).
- White dataframe cells on a dark page came from the app still resolving to the light theme while the browser forced dark: the grid canvas paints from the app theme. Pinning `base = "dark"` fixed it (canvas sampled rgb(23,22,20)). Appearance is now locked to dark - remove the line to unlock.

## Stop-noise guard

- `desk/orchestrator.py` `MIN_STOP_ATR = 0.25`: `review()` drops a setup whose stop is under 0.25 of the 1h ATR, journaling `skipped/stop_too_tight`, before backtest/sentiment/committee. Fails open without an ATR.
- Trigger: a TAO short with `stop_distance` 0.0005 (about 0.05 ATR) and a "20:1 R:R" rationale; only the committee had caught it before.

Related: the agent-timeout overlap note (`desk-agent-timeout-overlap-shared-opencode-service-keeps-gen-78fe9359`) covers the mid-response model handoff issue.
