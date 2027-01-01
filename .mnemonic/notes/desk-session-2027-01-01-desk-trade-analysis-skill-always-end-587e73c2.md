---
title: >-
  Desk session 2027-01-01: desk-trade-analysis skill always ends reviews with
  Recommendation summary
tags:
  - freqtrade
  - desk
  - trade-review
  - skill
  - recommendation
  - rules-v9
  - epoch-001
lifecycle: permanent
createdAt: '2027-01-01T22:25:32.951Z'
updatedAt: '2027-01-01T23:33:09.276Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502
    type: related-to
  - id: desk-session-2026-12-19-desk-trades-command-epoch-001-card-p-43da742d
    type: related-to
  - id: desk-agent-model-requests-per-minute-during-one-desk-cycle-m-6252aad9
    type: related-to
memoryVersion: 1
---
# Desk session 2027-01-01: trade-review skill always ends with a Recommendation summary

**When:** 2027-01-01 14:21 PST (22:21 UTC)
**Request:** Operator asked to update the desk-trades skill so every closed-trade review response always ends with a `Recommendation:` summary, even when the recommendation is just "no change after Trade #NN analysis".

**Changes made:**

- `.opencode/skills/desk-trade-analysis/SKILL.md` Output section: epoch record now comes before a mandatory final `Recommendation:` summary line. Exact rule added: "Always end the response with a final `Recommendation:` summary line, even when nothing needs to change - for example `Recommendation: no change after Trade #83 analysis`. It comes after the epoch record, states whether any knob, config, strategy or process change is recommended, and never applies a change."
- `CHANGELOG.md` top entry dated 2027-01-01 14:21 PST documents the skill output rule.
- Behavior remains report-only: no config, strategy, journal, state or bot restart; the skill's memory MCP `remember` write is still the only write it performs.
- Working tree also carried the earlier uncommitted v9 freshness-guard changes (`desk/market.py`, `desk/config.py`, `desk/orchestrator.py`, `desk/journal.py`, tests, docs, CHANGELOG) from 2026-12-30; these were committed together and pushed to `origin/develop`.

**Tests:** `.envScriptspython.exe -m pytest testsdesk -q` -> 293 passed, 1 DeprecationWarning (fastapi telemetry), 9.48s.

**Related earlier outcome:** Trade #83 PUMP short review stored in memory (`trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502`); v9 Epoch 001 n=10, net +72.25412325 USDC, PF_R 1.7191, 8/10 wins, no knob change.

**Verify:** Next `desk-trades` review must end with epoch record followed by `Recommendation: ...`. No bot restart required; skill is prompt-only documentation.
