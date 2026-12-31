---
title: >-
  Trade review 2026-12-30: trades #68-71 closed (v8 n=3 all stop_loss, -65.89
  USDC; #68 v7 carryover +1.03; #68 stale-snapshot guard gap)
tags:
  - freqtrade
  - desk
  - trade-review
  - uni
  - ena
  - aave
  - journal-v8
  - be-lock
  - stale-snapshot
  - epoch-001
lifecycle: permanent
createdAt: '2026-12-31T00:45:00.851Z'
updatedAt: '2026-12-31T00:45:02.735Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-zec-short-67-29-23-usdc-desk-max-los-5f92b025
    type: follows
  - id: desk-fix-2026-12-30-funding-aware-be-lock-journal-v8-fixes-s-c16e5ad1
    type: related-to
  - id: desk-pre-execute-entry-guard-v6-closes-strk-58-stale-snapsho-c2bb7e24
    type: related-to
memoryVersion: 1
---
# Trade review 2026-12-30: trades #68-71 closed; v8 sample n=3 all stop_loss; UNI #68 stale-snapshot guard gap

## Status

Report-only review of closed desk trades #68-#71 (dry run, Hyperliquid, 71 total closed, 0 open at review). Latest trade id is **#71**. Window: closes 2026-12-30 23:51:32 UTC through 2026-12-31 00:34:02 UTC (2026-12-30 15:51-16:34 PST). Sources: tradesv3.dryrun.sqlite, user_data/desk/journal.jsonl, user_data/desk/archive/journal_0007_v7_20261229-20261230.jsonl, stop_events.jsonl, desk_state.json, epoch-001.md, 1m parquet archives.

## Batch scorecard (#68-#71)

- 4 closed, all short and faded (`fd=1`), all fetched from technician long setups.
- Net **-64.86 USDC**; gross -60.83; fees 4.03; funding -0.0037 (cost); win rate 25% (1/4); avg net R **-0.789R**; max R drawdown 3.184R.
- Split by rules version:
  - **v7-origin carryover #68 UNI** (opened v7, closed after v8 cutover, excluded from v8 epoch count): +1.0336 USDC, +0.0291R net (gross +0.0605R), MFE 0.577R, exit trailing_stop_loss (0.5R BE lock), hold 107.4 min.
  - **v8 #69 ENA / #70 AAVE / #71 UNI**: n=3, net **-65.89 USDC**, gross -62.98, fees 2.92, funding 0, win rate 0%, avg net R **-1.061R**, PF **0.00**, max DD 3.184R, all exit stop_loss, holds 46.3 / 23.4 / 20.6 min, peaks 0.135R / 0.160R / 0.111R.
- Exit table: stop_loss n=3 net -65.89 (peaks 0.111-0.160R); trailing_stop_loss/BE lock n=1 net +1.03 (peak 0.577R).

## Per-trade notes

- **#68 UNI short (cycle eafd9db32238, v7, fd=1, 5x, margin 247.48)**: opened 2026-12-30 22:19:18 UTC at 4.9497, closed 2026-12-31 00:06:42 at 4.9411 for +1.0336 USDC (+0.0291R net). BE lock armed 22:58:06 at 4.93782072; funding -0.0037 USDC was negligible (v8 lock would be 4.9378355). Entry fill 4.9497 was **1.01% above the planned zone [4.85, 4.90]**, while trade_context recorded mark 4.9000, archive_age_min 9.3, zone_drift 0.0. Root cause: cycle refresh ran 22:12:02 UTC (last archived bar 22:10 close 4.9000); the 22:11 1m bar spiked high 4.9657 / close 4.9463 on 250,900 volume; UNI was evaluated at 22:16:48 and pre-execute guard ran at 22:19:18 with snapshot age 9.3 min, under `max_snapshot_age_min=10.0`, so no refresh fired. **Logic gap in freshness guard**: technician/committee/guard all used the pre-breakout 4.90 snapshot; recommend forcing archive refresh or live ticker check before technician/execute when cycle-age is more than ~1-2 min, and/or lowering the 10m age limit; not applied. Minor: #68 has two `initial` stop_events rows (second at 22:50:34 after engine restart, expected in-memory reset, stop unchanged).
- **#69 ENA short (cycle fb9365faba5f, v8, 5x)**: opened 23:05:13 at 0.1263, stop 0.12933 hit 23:51:32 at 0.12941 (requested 0.12944), net -31.6283 (-1.064R). Peak 0.135R < 0.5R; stop loss followed knobs; no red flag. Overshoot 0.061% (0.084% requested).
- **#70 AAVE short (cycle be2a8a5eceda, v8, 5x)**: opened 00:07:18 at 96.915, stop 98.5916 hit 00:30:42 at 98.591 (requested 98.61), net -22.4202 (-1.052R). Peak 0.160R < 0.5R; followed knobs; no red flag.
- **#71 UNI short (cycle 37f2b8942593, v8, 3x)**: opened 00:13:23 at 4.9291, stop 5.0030 hit 00:34:02 at 5.0036, net -11.8455 (-1.068R). Peak 0.111R < 0.5R; followed knobs; no red flag.
- All enforcements matched: side short == faded side, stop distances from tags, leverage <=5, margin ~2.5% equity, positions/side <=2, funding/fees present, ENA immediate re-entry blocked by loss cooldown at 00:05:18.

## Counterfactual / data coverage

- 1m archive coverage in trade windows had no gaps: UNI #68 109/109 bars, ENA 48/48, AAVE 25/25, UNI #71 23/23. Forward data stored through ENA 00:22, AAVE 00:31, UNI 00:37 UTC; second post-close refresh pending for later closes.
- Peak R at current thresholds: #68 0.577R armed BE lock at 0.5R, no trail (0.7R not reached); #69-#71 never reached 0.5R, so no BE/trail locked. Counterfactual only: a BE threshold at/below 0.135R on #69 or 0.160R on #70 could have armed a valid lock (favorable moves 0.324% / 0.277% > 0.24% lock distance) before their reversals, turning ~-1.06R / -1.05R into near-BE exits; #71's 0.111R peak (0.166% move) is inside the 0.24% lock distance so the formula would put the lock on the wrong side of the mark. No tuning applied; epoch rules forbid mid-sample tuning.

## Epoch record

- Active card: **Epoch 001 v8** (opened 2026-12-30 PST; review at n=100 or 6 weeks). Count contribution: **n=3** (#69-#71); #68 is v7-origin and excluded. Sample so far: net -65.89 USDC, PF 0.00, win rate 0%, avg net R -1.061R, max DD 3.184R. n=3 is descriptive only; keep rules, epoch stays OPEN, no action.
