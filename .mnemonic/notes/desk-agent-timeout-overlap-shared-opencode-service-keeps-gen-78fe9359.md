---
title: >-
  Desk agent timeout overlap: shared OpenCode service keeps generating after a
  retry starts
tags:
  - freqtrade
  - desk
  - agent-timeout
  - opencode-service
  - overlap
lifecycle: permanent
createdAt: '2026-12-20T15:23:46.908Z'
updatedAt: '2026-12-20T23:28:48.599Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
  - id: desk-session-2026-12-19-desk-trades-command-epoch-001-card-p-43da742d
    type: related-to
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
memoryVersion: 1
---
# Desk agent attempt overlap - issue and resolution (2026-12-20)

**Issue:** Watching the desk cycles, Grok 4.7 High was mid-response in the technician stage when Gemma 4 started on the same pair. This is not the orchestrator running two attempts in parallel - the retry only starts after the previous attempt times out - but the model generation runs in the shared OpenCode background service (`opencode-cli.exe serve --service`), so killing the `run` client's process tree in `desk/agent_runner.py` cannot stop it. The timed-out response keeps streaming, burns quota, and its output is discarded.

**Evidence** (APT/USDC:USDC short, 2026-12-20 Pacific), per-attempt timings read from the service DB `C:\Users\c_sia\.local\share\opencode\opencode.db`, table `session_v2` (`time_created`, `time_busy`, `time_idle`, `model`, `tokens_output`, `cost`):

- Grok 4.7 High: 182s generation, 858 output tokens - killed at the 180s cap 2 seconds before finishing.
- Gemma 4 26B: 261s generation, 131 tokens - also over the cap, killed while still generating.
- Gemini 3 Flash: 7s, 131 tokens - finally answered.

The `[desk] ... ok in Xs` stderr lines are not persisted anywhere; the service DB is the only source of per-attempt timing.

**Resolution applied:** `desk/config.py` default `agent_attempt_timeout_sec` raised 180 -> 360 (`DESK_AGENT_ATTEMPT_TIMEOUT_SEC` still overrides). `FT-OPERATIONS.md` and `CHANGELOG.md` updated; 140 desk tests pass. The change was uncommitted at the time of writing.

**Caveats:** Gemma 4 routinely takes 245-297s and once produced zero output after 297s, so a longer cap also lengthens a dud attempt.

**Pending:** adding `--standalone` to the agent command in `desk/agent_runner.py` `command()` would give each attempt a private server inside the killed process tree, closing the overlap completely. Not applied - waiting on an operator decision. The earlier process-tree kill fix (`taskkill /T /F`) is committed and covers launcher/worker pairs only.
