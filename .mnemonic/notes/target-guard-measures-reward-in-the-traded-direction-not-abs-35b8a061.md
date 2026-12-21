---
title: 'Target guard measures reward in the traded direction, not absolute distance'
tags:
  - freqtrade
  - desk
  - risk-guard
  - target-r
  - fade
lifecycle: permanent
createdAt: '2026-12-21T16:02:20.060Z'
updatedAt: '2026-12-21T16:02:20.684Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
memoryVersion: 1
---
# Target guard: signed reward, not absolute distance (2026-12-21)

**Bug:** `review()` in `desk/orchestrator.py` checked the 1R target rule with `abs(target - entry)`. The distance is unsigned, so a target on the wrong side of the entry looked as good as one on the right side. The fade mirrors the target (`apply_variant`), which keeps the distance the same, so a sub-1R target survived the guard after the flip.

**Found on:** the 07:26 PST cycle, 2026-12-21. The ZEC short targeted 616.8 against a 628.75 zone midpoint with a 2.9% stop, only 0.66R. The fade flipped it to a long targeting 640.7 and the guard saw the same 0.66R as a pass, so the setup went through to backtest and committee.

**Fix:** reward is `(entry - target)` for a short and `(target - entry)` for a long. A target on the wrong side gives negative reward and is dropped as `skipped/target_too_close`; the mirrored sub-1R target is caught too. The journal payload records `target_r`, which is now negative for a wrong-side target.

**Tests:** 158 desk tests pass. Two new: a wrong-side target is dropped with negative `target_r`, and a faded sub-1R target is dropped. Two older tests had their own short targets above the entry zone and were passing only because of the absolute-value bug; their targets were moved below the zone.

Uncommitted at the time of writing. Files: `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`.
