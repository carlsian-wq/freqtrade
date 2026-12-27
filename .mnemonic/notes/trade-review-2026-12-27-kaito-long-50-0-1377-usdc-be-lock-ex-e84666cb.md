---
title: >-
  Trade review 2026-12-27 KAITO long #50: +0.1377 USDC BE-lock exit,
  stale-archive zone drift (report only)
tags:
  - freqtrade
  - desk
  - trade-review
  - kaito
  - be-lock
  - entry-zone
lifecycle: permanent
createdAt: '2026-12-27T14:59:11.316Z'
updatedAt: '2026-12-27T23:42:36.532Z'
role: summary
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
  - id: trade-review-2026-12-27-strk-long-51-and-super-long-52-23-97-f3d90634
    type: related-to
memoryVersion: 1
---
Report-only review of KAITO/USDC:USDC long trade 50 (cycle 39b53145a05d, faded from technician short, fd=1), opened 2026-12-27 14:23:14 UTC (06:23:14 PST), closed 14:42:22 UTC (06:42:22 PST), hold 19m 07.5s, Freqtrade dry run.

## Headline metrics (single-trade window, descriptive only)

- Entry 0.11054 (requested 0.11052), exit 0.11066 (requested 0.11067), amount 6729 KAITO, notional 743.82 USDC, margin 247.92 USDC at 3x, stop tag 0.0073 (0.73%), initial stop 0.10973306, 1R = 0.000806942 price = 5.4299 USDC.
- Gross +0.80748, fees 0.66980 (0.045% each side on notional), funding 0.0 (19 min hold crossed no funding hour), net +0.13768 USDC (+0.0254R, close_profit +0.000555). Peak 0.11115 = +0.756R; MAE 0.1103 = -0.297R. Win rate 1/1, PF n/a (no losses).
- Decision inputs: technician short on stale archive snapshot (KAITO 1m last bar 14:01 UTC close 0.10965, ~19 min old), faded to long per fade_setups=True. Backtest 164 trades, PF 1.303, Sharpe 3.175, expectancy +0.00171, max DD 0.216%, walk-forward 4/4 positive stable, MC P(profit) 0.6865, P(ruin) 0.411 borderline, primary KAITO expectancy -0.000072 (40 trades). Sentiment -0.5. Committee agree 0.6. Risk approved 3x (exchange max 5x), margin 247.92, risk_amount 5.43, no violations. Passes v4 gate.

## Exit and normal checks

- BE lock fired at 14:39:21 UTC at peak 0.57R: stop 0.10973306 -> 0.11069476 (entry * (1 + 0.0009 fee + 0.0005 buffer) = 0.11069476). Stop never loosened.
- Peak later reached 0.756R (max_rate 0.11115) at 14:40 UTC. Trail eligible (>= 0.7R) but trail candidate = 0.11115 - max(0.45% * 0.11115 = 0.000500175, ATR 0.000424286) = 0.110649825, looser than BE 0.11069476, so no trail tightening and no trail event. Exit label trailing_stop_loss / is_stop_loss_trailing=1 is Freqtrade's custom-stop label; actual trigger was the BE lock.
- 14:42 UTC 1m bar low 0.11061 traded through stop 0.11069476; exit fill 0.11066 = 3.5 ticks / 0.0314% below stop, normal stop-market overshoot absorbed by the 0.05% BE cushion. No scale-out (peak < 1R), no TP (peak < 0.11165), no signal-flip exit for fd=1. No envelope, funding, fee, or join anomalies. Journal cycle rows are in v3 archive (v4 rotation at 06:31 PST while trade was open); close row pending next hourly cycle.

## Anomaly (logic/design gap, not strategy following knobs)

- Entry did not match the plan's zone: planned zone [0.10962, 0.10968], fill 0.11054 = +0.784% above zone high (+0.812% above zone mid). Snapshot data was stale: 1m archive refresh at cycle start 14:01:44 UTC left KAITO last bar 14:01 close 0.10965; KAITO was the 6th candidate and technician ran 14:20 UTC. Committee/execute had no fresh mark or zone/freshness guard; forceenter is market. Target from fill 0.11165 is +1.38R vs +2.50R planned from zone mid; peak R was 0.756 instead of about 1.87R from zone mid, so 1R scale-out never armed and BE/trail thresholds shifted.
- Recommendation (not applied): deterministic staleness/zone guard before backtest/committee/execute - require fresh snapshot (e.g., refresh pair or reject when archive_age > a few minutes) and require mark within/near entry zone (or limit entry at zone; recompute stop/target from live fill if chasing; include mark/age in committee prompt and trade_context). No strategy/config/state edits made.

## Counterfactuals and forward data

- BE buffer 0.0005 rescued the trade: without buffer stop 0.11063949, assumed same 3.5-tick slip fill 0.11060473 -> net -0.234 USDC; zero-overshoot at current BE stop -> net +0.371 USDC. Trail at 0.45% never beats BE at this peak; with 1x ATR floor even tighter trail_pct gives candidate 0.1107257 only. In-zone mid 0.10965 hypothetical with same exit fill 0.11066 would net about +6.13 USDC (+1.14R), but price never returned to zone after 14:20 UTC (post-14:20 low 0.11042), so a zone limit would not have filled.
- 1m archive forward path only through 14:43 UTC (close 0.11061); horizon refresh job due 15:13:37 UTC (07:13:37 PST) for the full 30-minute post-exit path. Epoch-001 open; window 1 trade, PF n/a, win rate 100%, descriptive only (<30 trades).
