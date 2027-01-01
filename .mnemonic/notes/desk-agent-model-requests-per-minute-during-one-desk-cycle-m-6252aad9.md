---
title: >-
  Desk agent model requests per minute during one desk cycle (measured
  2027-01-01)
tags:
  - freqtrade
  - desk
  - models
  - rate-limits
  - agents
  - cycle
  - opencode-db
lifecycle: permanent
createdAt: '2027-01-01T23:33:08.084Z'
updatedAt: '2027-01-01T23:48:41.892Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: desk-session-2027-01-01-desk-trade-analysis-skill-always-end-587e73c2
    type: related-to
  - id: desk-agent-check-google-profile-assignments-and-rate-limit-f-b156efec
    type: related-to
memoryVersion: 1
---
# Desk agent model requests per minute during one desk cycle (measured 2027-01-01)

**When:** 2027-01-01 15:32 PST (23:32 UTC)
**Question:** Calculate then list the number of model requests per minute each desk agent makes during one desk cycle.

**Method:** Counted model round trips as assistant-message rows in OpenCode's session store `C:/Users/c_sia/.local/share/opencode/opencode.db` (sessions titled `desk %`), mapped each session by creation time into the enclosing completed desk cycle from `user_data/desk/journal.jsonl` (`cycle/start` to `cycle/done`). Sample: 30 completed cycles on 2027-01-01 UTC; mean cycle 11.74 min (median 11.71, range 7.44-17.64). Desk agent calls run sequentially inside a cycle.

**Request-per-invocation behavior:**

- `desk-scout`: normally 1 model request per cycle (1 per invocation); average 1.27/cycle from rare provider transport retries (observed 1 session with 6 requests).
- `desk-technician`: 1 request per candidate invocation (avg 1.01); avg 5.63 requests/cycle (avg 5.6 candidates reviewed/cycle).
- `desk-backtester`: normally 2 requests per invocation (turn 1 requests shell tool, turn 2 returns JSON); observed avg 2.1 per session, 2-4 due wrong-tool retry or tool retries; avg 3.0 sessions/cycle -> 6.30 requests/cycle.
- `desk-sentiment`: 1 request per setup that clears the backtest gate; avg 0.433 requests/cycle (13 sessions in 30 cycles).
- `desk-committee`: 1 request per setup that clears the backtest gate; avg 0.433 requests/cycle (13 sessions in 30 cycles).
- `desk-executor`: 0 model requests per cycle - although `.opencode/agents/desk-executor.md` exists, `Orchestrator.execute()` is deterministic Python/risk guard/API submit and never invokes it.

**Measured table (30 completed cycles, mean 11.74 min/cycle):**

| Agent | Requests/cycle | Requests/min of cycle | Requests/active min |
| --- | ---: | ---: | ---: |
| desk-scout | 1.27 | 0.11 | 6.1 |
| desk-technician | 5.63 | 0.48 | 1.0 |
| desk-backtester | 6.30 | 0.54 | 1.7 |
| desk-sentiment | 0.43 | 0.04 | 3.5 |
| desk-committee | 0.43 | 0.04 | 1.2 |
| desk-executor | 0 | 0 | 0 |
| **Total** | **14.07** | **1.20** | - |

**Worst-case design** (`max_candidates=6`, all six setups reach committee): scout 1 + technician 6 + backtester 12 (6 invocations x 2 requests) + sentiment 6 + committee 6 = **31 model requests/cycle**; at 11.74 min/cycle = **2.64 requests/min total** (scout 0.085, technician 0.511, backtester 1.022, sentiment 0.511, committee 0.511).

**Observed bursts:** peak 60-second windows on 2027-01-01: scout 6 (retry storm), backtester 4, technician 2, sentiment 1, committee 1. Well under normal provider RPM caps.
**Example full cycle:** 18:01:13-18:14:42 UTC (13.48 min, cycle that opened #83): 18 requests total - scout 2, technician 5, backtester 9, sentiment 1, committee 1, executor 0 = 1.34 req/min overall.

**Excluded:** scheduled pre-cycle `agent_health` probe (direct model probes, not a desk-agent call; cached per unique model).
**Sources:** `C:/Users/c_sia/.local/share/opencode/opencode.db` (session_v2, session_message), `user_data/desk/journal.jsonl`, `desk/orchestrator.py`, `desk/config.py` (`max_candidates=6` default), `.opencode/agents/*.md`. No files changed; analysis only.
