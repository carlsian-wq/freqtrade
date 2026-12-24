---
title: Scout scan must pass Laguna or OpenCode uses the Kimi default
tags:
  - freqtrade
  - desk
  - models
  - scout
lifecycle: permanent
createdAt: '2026-12-24T19:10:27.715Z'
updatedAt: '2026-12-24T19:10:29.954Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: backtester-on-nemotron-3-5-lightning-executor-on-nano-omni-bafc951d
    type: related-to
memoryVersion: 1
---
The desk scout file stayed on nvidia/poolside/laguna-xs-2.1, but the 2026-12-24 11:05 PST hourly scan ran on Kimi K3. The journal recorded model null and attempts 1.

The cause is a stage-name mismatch. The scout call uses stage scan. RETRYABLE_STAGES listed scout, not scan, so_agent skipped the model chain and ran opencode run --agent desk-scout with no -m. The user OpenCode config default is nim-proxy/nim-kimi, and that default won over the agent file.

Fixed the same day: RETRYABLE_STAGES now includes scan as well as scout. The scout is launched with Laguna first, then the roster fallbacks, and the journal stores the model that ran. The cycle already in progress was left on Kimi. The handoff zip desk-handoff-2026-12-13.zip includes the fix. Test: tests/desk/test_orchestrator.py test_scan_stage_passes_the_assigned_model.
