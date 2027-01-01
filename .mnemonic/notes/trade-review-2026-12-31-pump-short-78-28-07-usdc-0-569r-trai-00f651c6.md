---
title: >-
  Trade review 2026-12-31 PUMP short #78 +28.07 USDC (+0.569R) trail clean; v9
  Epoch 001 n=4, no new logic bug
tags:
  - freqtrade
  - desk
  - trade-review
  - pump
  - rules-v9
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-31T14:40:57.702Z'
updatedAt: '2027-01-01T17:28:30.896Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-31-overnight-72-76-43-59-usdc-v8-origin-b6fe7714
    type: related-to
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
  - id: trade-review-2026-12-31-hype-short-77-19-64-usdc-0-590r-trai-c7efa434
    type: related-to
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: trades-80-81-pump-short-review-trailing-stop-loss-stop-loss--337e4f0e
    type: related-to
memoryVersion: 1
---
# Trade #78 review (2026-12-31 UTC)

**Window:** trade #78 closed 2026-12-31 14:30:18 UTC (06:30 PST); Freqtrade AI perps desk, dry run. Report only: no config, strategy, journal, state or bot changes. Journal `close` row not written yet at review time 14:38 UTC (expected next hourly loop ~15:01 UTC); DB trade/orders and stop_events are complete.

**Sources:** `tradesv3.dryrun.sqlite` (`trades` id 78, `orders`), `user_data/desk/journal.jsonl` cycle `294571ecc294` (technician, fade, backtest, sentiment, committee, risk, refresh, execute, trade_context), `user_data/desk/stop_events.jsonl`, `user_data/desk/desk_state.json`, `user_data/desk/epochs/epoch-001.md`, PUMP 1m parquet and `archive_watch.json`.

## Headline metrics (trade #78)

- Pair/side: **PUMP/USDC:USDC short**, v9, tag `desk:294571ecc294:sl=0.0400:fd=1` (faded technician long).
- Open 13:07:29 UTC at 0.003809; close 14:30:18 UTC at 0.003719 (requested 0.00372); amount 323,932 PUMP; margin 246.77 USDC; leverage 5x.
- **Net +28.07172442 USDC (+0.5688R)**; gross +29.15388; fees 1.09735; funding +0.015196 (net received); hold 82.82 min.
- MFE/peak 0.768R (min_rate 0.003692); MAE 0.276R (max_rate 0.003851); giveback 0.199R.
- Exit reason: `trailing_stop_loss`.

## Exit-reason table (trade #78)

| Exit reason | n | Net USDC | Peak R | Hold |
| --- | ---: | ---: | ---: | ---: |
| `trailing_stop_loss` | 1 | +28.0717 | 0.768R | 82.82 min |
| all other reasons | 0 | - | - | - |

## Plan and exit audit (no anomaly)

- Entry decision: technician long (confidence 0.66) faded to short; zone [0.0038,0.00386], stop_distance 0.04, targets [0.0036]. Backtest 38 trades, PF 1.99, Sharpe 4.38, expectancy +0.0152, walk-forward stable, MC P(profit) 95.65%; primary pair share 2.63% (1 trade, negative) acknowledged. Sentiment 0.2 for short. Committee agree confidence 0.72 at mark 0.003833 (age 2.0 min, drift 0.0).
- Risk approved leverage 5x (pair max 10x), margin 246.77 (2.5% equity, under 10% cap), risk_amount 49.3544 (0.5% equity, under 2.5% cap), capacity 1/4 positions before entry. Executed side matched faded side.
- Pre-execute refresh at 13:07:28 UTC added bars through 13:06; execute market mark 0.003826 (age 0.5 min, drift 0.0); fill open_rate 0.003809 was 0.44% below mark and inside zone [0.0038,0.00386]. Trade_context v9 records open_rate beside mark; clean.
- Stop path in `stop_events.jsonl`: initial 0.00396136 (entry*1.04) at 13:07:29; BE lock 13:48:06 at peak 0.505R, stop 0.00379986 (positive funding rebate ignored, as v8 requires); trail 14:04:41 at peak 0.722R stop 0.00372979; trail 14:05:06 at peak 0.768R stop 0.00372464; trail 14:20:01 at peak 0.768R/r_now 0.63 stop 0.00372129 (tighter). Final DB stop 0.003719 is a hair tighter than last logged 0.00372129, below the 5e-4 relative stop-logging threshold so no extra row; 14:30 bar high 0.003727 triggered it, fill 0.003719/0.00372. All moves tightened; no loosened stop, no scale-out (peak 0.768R < 1.0R scale threshold), TP not reached.

## Counterfactual and forward path

At review time 14:38 UTC the PUMP 1m archive ended at 14:31 UTC (one full post-exit bar): low 0.003718, high 0.003734, close 0.003733. Versus exit 0.003719: at most +0.0066R favorable, 0.0985R adverse, last close -0.092R. **+30m and +60m forward bars are missing**; archive_watch has a horizon job for PUMP due 2026-12-31 15:01:33 UTC (attempts 0), so the missing tail is pending, not a permanent gap.
BE-only counterfactual: exit at the 0.00379986 lock would net about +0.038R after fees/funding; the trail captured about +0.53R more than BE-only (actual +0.5688R), giving back 0.199R from the 0.768R peak.

## Anomaly pass

- **#78: no logic bug.** Rule-following profitable trade: v9 entry clean and in zone, BE lock armed at 0.505R with funding rebate ignored, trail armed at 0.7R and only tightened (ATR-based ratchet), stop triggered by a bar high above the final stop, no envelope violation. No recommendation to change knobs.
- Operational note: journal `close` stage for #78 is pending the next hourly loop (~15:01 UTC), not missing from the engine; DB already has the close row with fees and funding.

## Epoch record

- **Active Epoch 001 v9** (`user_data/desk/epochs/epoch-001.md`): closed sample now **n = 4** (#74, #75, #76, #78), all v9-origin. Net **+50.6042 USDC**; gross +54.9237; fees 4.4116; funding +0.0921; win rate **4/4 (100%)**; **PF_R infinite/undefined** (zero losing trades); avg R **+0.6326R**; max DD_R **0**; avg giveback 0.4965R. #77 HYPE short is open and excluded; #72-#73 are v8-origin and excluded.
- **Decision:** descriptive only at n = 4 (<30 closed trades) - no threshold read, no sizing change, no knob change; keep collecting toward n = 100 or 6 weeks. Desk state: day 2026-12-31, daily_locked false.
