---
title: >-
  Desk session 2026-12-19: /desk-trades command, epoch-001 card, PENDING label,
  fd entry tag
tags:
  - freqtrade
  - desk
  - epoch
  - dashboard
  - entry-tag
  - skills
lifecycle: permanent
createdAt: '2026-12-20T04:37:55.338Z'
updatedAt: '2027-01-01T22:25:34.146Z'
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: follows
  - id: desk-agent-timeout-overlap-shared-opencode-service-keeps-gen-78fe9359
    type: related-to
  - id: trade-review-2026-12-23-pst-wld-short-16-0-577r-trail-armed--8cfcb209
    type: related-to
  - id: desk-session-2027-01-01-desk-trade-analysis-skill-always-end-587e73c2
    type: related-to
memoryVersion: 1
---
# Desk session 2026-12-19 evening: slash command, epoch card, PENDING label, fd tag

All in `C:\Users\c_sia\Documents\GitHub\freqtrade` (uncommitted local edits). 137 desk tests pass at the end.

## Slash command vs skill

- `.opencode/commands/*.md` are the files behind the `/` menu; skills (`.opencode/skills/*/SKILL.md`) are never slash entries - the agent loads them via its skill tool.
- Created `.opencode/commands/desk-trades.md` (description: 'Review closed desk trades - report only, never change knobs'): loads the `desk-trade-analysis` skill, forwards `$ARGUMENTS`. Commands load at session start, so a new chat session is needed to see it.
- hyperliquid-bot has `.opencode/commands/scalper-trades.md` and `swing-trades.md`; brk-out-bot has `breakout-trades.md`. The global skills folder `C:\Users\c_sia\.config\opencode\skills` is empty.

## Epoch 001 (fade edge forward sample)

- Created `user_data/desk/epochs/epoch-001.md` (status OPEN): review at 100 valid closed round trips or 6 weeks; baseline n=2 (SOL +13.25, TAO +7.79 trail wins).
- Metrics computed once at review, in R: expectancy, profit factor, win rate, max drawdown of the cumulative-R curve, average peak-to-exit giveback.
- Fixed thresholds: PF >= 1.2 and expectancy > +0.1R -> keep (maybe size up); PF 1.0-1.2 -> keep, no sizing change; PF < 1.0 -> revert the fade (`DESK_FADE_SETUPS=0`) or pause.
- Any knob change resets the count and starts a new epoch card; no re-tuning on the same sample.

## Desk journal '?' -> PENDING

- `desk/report.py` `latest_cycle` now records `last_stage`; `format_brief` prints `Decision: PENDING at the <stage> stage` when no decision exists yet; `dashboard.py` label fallback is `pending`.
- Cause of the '?': the dashboard's 30s auto-refresh caught the FIL cycle between `committee/ok` and `committee/agree`. Not a pipeline bug - the trade opened a second later.

## Entry tag fade metric

- `trades.enter_tag` is now `desk:<cycle_id>:sl=<distance>:fd=<0|1>` (`desk/orchestrator.py` `execute(..., faded=...)`): `fd=1` = faded side traded, `fd=0` = technician's own side. Old trades have no `fd` - treat as unknown, not 0.
- 1R = `open_rate * sl` from the tag; `stop_from_tag` (strategy and dashboard) still picks the `sl=` segment.
- Why: the 04:07 UTC cycle ran with `fade_setups=false`, so FIL trade 4 (short 0.45094, 3x) and TRUMP trade 5 (short 0.75613, 3x) were anti-fade while SOL/TAO were faded - mixed eras without a marker.

## Closed book at the time (dry run)

- SOL short: trailing_stop_loss +13.25 USDC, peak 1.038R, exit +0.79R. TAO short: trailing_stop_loss +7.79 USDC, peak 1.598R, exit +1.27R. BTC test trade: force_exit -0.36 USDC (excluded from scoring).
- Both trail exits gave back ~0.25-0.33R from peak - expected trail behavior. No stop ever loosened (24 stop events checked).

## Ops notes

- `memory.update` with `{ heading: ... }` selector returned `{"action":"updated"}` but did not change the build-state note content - verify after updating, or write a separate note (this one).
- Descriptions of the 100-trade epoch question: 100 is a floor to judge the edge; 200-300 before tuning knobs; keep a date span on the epoch and a continuous per-trade bug pass.
