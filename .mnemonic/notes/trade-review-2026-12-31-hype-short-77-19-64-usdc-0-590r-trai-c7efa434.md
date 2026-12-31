---
title: >-
  Trade review 2026-12-31 HYPE short #77 +19.64 USDC (+0.590R) trail clean; v9
  Epoch 001 n=5, no new logic bug
tags:
  - freqtrade
  - desk
  - trade-review
  - hype
  - rules-v9
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-31T16:28:05.096Z'
updatedAt: '2026-12-31T17:33:35.333Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-31-pump-short-78-28-07-usdc-0-569r-trai-00f651c6
    type: related-to
  - id: trade-review-2026-12-31-overnight-72-76-43-59-usdc-v8-origin-b6fe7714
    type: related-to
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
memoryVersion: 1
---
# Trade #77 review (2026-12-31 UTC)

**Window:** trade #77 opened 2026-12-31 12:13:07 UTC (04:13 PST) and closed 16:02:42 UTC (08:02 PST); review run ~16:27 UTC. Freqtrade AI perps desk, dry run. Report only: no config, strategy, journal, state or bot changes. Journal close row recorded at 16:02:50 UTC.

**Sources:** `tradesv3.dryrun.sqlite` (`trades` id 77, `orders`), `user_data/desk/journal.jsonl` cycle `d0b6ce82901a` (refresh, technician, fade, backtest, sentiment, committee, risk, refresh, execute, trade_context, close), `user_data/desk/stop_events.jsonl`, `user_data/desk/desk_state.json`, `user_data/desk/epochs/epoch-001.md`, HYPE 1m parquet and `archive_watch.json`.

## Headline metrics (trade #77)

- **HYPE/USDC:USDC short**, rules v9, tag `desk:d0b6ce82901a:sl=0.0270:fd=1` (faded technician long).
- Open 12:13:07 UTC at 71.307; close 16:02:42 UTC at 70.112 (requested 70.107); amount 17.3 HYPE; margin 246.72 USDC; leverage 5x.
- **Net +19.64066843 USDC (+0.5897R)**; gross +20.6735; fees 1.10095; funding +0.068115 (net received); hold 229.59 min.
- MFE/peak 0.816R (min_rate 69.736); MAE 0.246R (max_rate 71.78); giveback 0.226R.
- Exit reason: `trailing_stop_loss`.

## Exit-reason table (trade #77)

| Exit reason | n | Net USDC | Peak R | Hold |
| --- | ---: | ---: | ---: | ---: |
| `trailing_stop_loss` | 1 | +19.6407 | 0.816R | 229.59 min |
| all other reasons | 0 | - | - | - |

## Plan and exit audit (no anomaly)

- Entry decision: technician long (confidence 0.65), zone [70.90, 71.20], stop 0.027, targets [73.04, 74.96]; faded to short, target [69.06]. Backtest 42 trades, WR 50%, PF 1.20, expectancy +0.00238, Sharpe 1.32, MDD 0.14%, walk-forward stable (window 4 negative; consistency 0.75), MC P(profit) 66.75% borderline; primary HYPE block 8 trades, expectancy +0.00262, share 19.05%. Sentiment score -0.4 for short (headlines mostly bullish; bears factors present); committee agreed at confidence 0.60, explicitly calling sentiment "-0.4 adverse but not strong". Committee veto rule says "strongly against"; accepting -0.4 was a judgment call within its remit, not a rule breach.
- Risk approved 5x (pair exchange max 10x), margin 246.8145 USDC, risk_amount 33.32 USDC, 0 open positions at committee; well inside 10% margin / 4-position / 2.5% risk envelope. Actual margin 246.72 and 5x matched.
- v9 entry: committee mark 71.12, age 1.0 min, drift 0.0. Pre-execute refresh at 12:13:06 UTC added 4 bars through 12:12; execute mark 71.294, age 0.1 min, zone_drift 0.00132 (below 0.005 max tolerance); fill open_rate 71.307 was 0.018% above mark and 0.15% above zone top 71.20. Fresh snapshot and near mark; clean v9 entry, not the pre-v9 stale-snapshot pattern.
- Stop path: initial 73.232289 (entry * 1.027); BE lock 14:51:56 at peak 0.515R, stop 71.1358632 (positive funding rebates ignored, exact 0.24% below entry); trails 15:55:56 peak 0.708R stop 70.3005; 16:01:01 peak 0.734R stop 70.24457; 16:01:26 peak 0.756R stop 70.20257; 16:01:46 peak 0.778R stop 70.16057; 16:01:56 peak 0.816R stop 70.08757 (DB 70.087). Exit 16:02:42: 16:02 bar high 70.126 >= stop 70.087; fill 70.112 (requested 70.107). All stop moves tightened; no loosened stop. Peak 0.816R < 1.0R, so no scale-out was due; target 69.06 not reached (min 69.736); no TP; no stale/max-hold/flip.

## Counterfactual and forward path

At review time 16:27 UTC, HYPE 1m archive had 6 full post-exit bars (16:03-16:08 UTC): low 69.517, high 70.100, last close 69.767. Versus short exit 70.112: max favorable +0.309R, max adverse 0R (high 70.100 stayed 0.012 below exit; signed -0.0062R), last close +0.179R favorable. **+30m and +60m forward bars are missing**; archive_watch has HYPE horizon job due 2026-12-31 16:33:57 UTC (attempts 0), so the tail is pending refresh, not a permanent gap.
BE-only counterfactual: exit at the 71.1358632 lock nets about +0.0579R after fees/funding; the trail added about +0.532R over BE-only (actual +0.5897R), giving back 0.226R from the 0.816R peak. At the final trail the 1xATR leg (0.3516) was binding over 0.45% of peak (0.3138).

## Anomaly pass

- **#77: no logic bug.** Profitable rule-following trade. v9 entry fresh and within drift tolerance, BE lock armed at 0.5R with positive funding rebate ignored, trail armed at 0.7R and ratcheted only tighter, stop triggered by the 16:02 bar high above the final stop, no scale-out/TP/stale/flip and no envelope breach.
- Sentiment -0.4 was adverse to the short but the committee judged it not strong and agreed at 0.60; note as a qualitative observation, not a bug and no knob recommendation.

## Epoch record

- **Active Epoch 001 v9** (`user_data/desk/epochs/epoch-001.md`): closed sample now **n = 5** (#74, #75, #76, #77, #78), all v9-origin. Net **+70.24483218 USDC**; gross +75.5972; fees 5.5125; funding +0.1602; win rate **5/5 (100%)**; **PF_R infinite/undefined** (zero losing trades); avg R **+0.6240R**; max DD_R **0**; avg giveback 0.4425R. No open positions.
- **Decision:** descriptive only at n = 5 (<30 closed trades) - no threshold read, no sizing change, no knob change; keep collecting toward n = 100 or 6 weeks. Desk state: day 2026-12-31, daily_locked false.
