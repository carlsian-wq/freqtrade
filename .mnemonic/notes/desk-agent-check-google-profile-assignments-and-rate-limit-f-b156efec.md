---
title: Desk agent-check --google profile assignments and rate-limit fit (2027-01-01)
tags:
  - freqtrade
  - desk
  - models
  - google
  - gemini
  - rate-limits
  - agent-check
  - profile
lifecycle: permanent
createdAt: '2027-01-01T23:48:41.298Z'
updatedAt: '2027-01-02T01:27:40.913Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-agent-model-requests-per-minute-during-one-desk-cycle-m-6252aad9
    type: related-to
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: desk-fix-2027-01-01-technician-1r-first-target-25-key-backte-16b9f339
    type: related-to
memoryVersion: 1
---
# Desk agent-check --google profile assignments and rate-limit fit

**When:** 2027-01-01 15:48 PST
**Request:** Use the measured per-cycle RPM calculations and the attached Google free-tier CSV to pick models for a Google-only `desk agent-check --google` profile and make the assignments.

## Assignments (PROFILES["google"] in desk/agent_health.py)

| Agent | Model | Measured load |
| --- | --- | --- |
| desk-scout | google/gemini-3.1-flash-lite | 0.11 RPM / ~38 RPD |
| desk-technician | google/gemini-3.5-flash-lite#high | 0.48 RPM / ~169 RPD |
| desk-backtester | google/gemini-3.1-flash-lite | 0.54 RPM / ~189 RPD |
| desk-sentiment | google/gemini-3.5-flash-lite#high | 0.04 RPM / ~13 RPD |
| desk-committee | google/gemini-3.5-flash-lite#high | 0.04 RPM / ~13 RPD |
| desk-executor | google/gemini-3.5-flash-lite#high | 0 RPM / 0 RPD (still probed by agent-check) |

## Rate-limit reasoning (Google free-tier CSV)

- Gemini 3.5 Flash-Lite and Gemini 3.1 Flash-Lite: 15 RPM, 250K TPM, 500 RPD each.
- Measured demand: ~14.07 model requests/cycle x ~30 cycles/day = ~422 desk calls/day, plus the scheduled pre-cycle agent-check probes once per distinct current model per cycle (~30 probes/day/model).
- Split load: 3.5 Flash-Lite ~225 RPD (45%: 169 technician + 13 sentiment + 13 committee + 30 probes); 3.1 Flash-Lite ~257 RPD (51%: 38 scout + 189 backtester + 30 probes). Peak bursts <=6 req/min, prompts well below 250K TPM.
- Rejected as primaries: Gemini 3.8/3.6/3 Flash, Gemini 4 Hydrogen, Gemini Helium, Gemini 2.5 Flash Lite are 5-10 RPM / 20 RPD; the ~30/day probes alone exceed 20 RPD. Gemma 4 26B is 30 RPM / 16K TPM / 14,400 RPD: scout prompts are ~13.9K tokens, sentiment ~14.9K, committee up to 16.4K, backtester loops up to ~32K, tool support unverified, and it previously had 120-360s reasoning turns. Gemma 4 31B previously timed out at 120s. Gemini 4 Neon, 4 Carbon, 3.1 Pro and Deep Research show 0 free-tier RPM/TPM/RPD.

## Implementation and verification

- desk/agent_health.py: added PROFILES["google"] with the map above.
- desk/**main**.py: added --google to the mutually exclusive --subscribed/--openfree/--nvidia/--google/--mixmodel group.
- tests/desk/test_agent_health.py: test_apply_profile_google_uses_google_models_only.
- Probes: google/gemini-3.5-flash-lite#high ok 4.3s, google/gemini-3.1-flash-lite ok 1.1s, google/gemma-4-26b-a4b-it ok 1.4s. Both Flash-Lite models passed a shell-tool + JSON smoke call (3.1 in 2.1s, 3.5 in 5.1s).
- pytest tests/desk -q: 294 passed.
- desk agent-check --google dry run: 6 changed.
- Live .opencode/agents/desk-*.md files were NOT changed; desk stays on NVIDIA models until `.envScriptspython.exe -m desk agent-check --google --apply` (revert with --nvidia --apply). Profile sets current models only; retries still walk desk/agent_models.json rosters.
- Docs updated: FT-OPERATIONS.md (+ regenerated FT-OPERATIONS.html), STARTUP.md, HANDOFF-NEW-OPERATOR.md, CHANGELOG.md.
- Commit 30b6e40f1 "desk: add Google free-tier agent-check profile" pushed to origin/develop.
