---
title: >-
  Trade review 2026-12-31 overnight #72-#76 (+43.59 USDC): v8-origin split from
  v9 Epoch 001; no new logic bug
tags:
  - freqtrade
  - desk
  - trade-review
  - epoch-001
  - rules-v9
  - rules-v8
lifecycle: permanent
createdAt: '2026-12-31T13:55:19.556Z'
updatedAt: '2026-12-31T16:28:09.191Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-review-2026-12-30-eth-short-72-7-8341-usdc-desk-stale--8f6124b2
    type: related-to
  - id: desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010
    type: related-to
  - id: trade-review-2026-12-31-pump-short-78-28-07-usdc-0-569r-trai-00f651c6
    type: related-to
  - id: trade-review-2026-12-31-hype-short-77-19-64-usdc-0-590r-trai-c7efa434
    type: related-to
memoryVersion: 1
---
# Overnight desk review #72-#76 (2026-12-31 UTC)

**Window:** 2026-12-31 00:58:47-09:35:37 UTC (2026-12-30 16:58-2026-12-31 01:35 PST), Freqtrade AI perps desk dry-run. Report only: no config, strategy, journal, state, or bot restart; no live trading.

**Sources:** `tradesv3.dryrun.sqlite` (`trades`, `orders`), `user_data/desk/journal.jsonl` plus `user_data/desk/archive/journal_0008_v8_20261230-20261230.jsonl` (v8-origin #72-#73 decision rows), `user_data/desk/stop_events.jsonl`, `user_data/desk/desk_state.json`, Hyperliquid 1m parquet archive, `user_data/desk/epochs/epoch-001.md` and `epochs/archive/epoch-001-v8.md`.

## Headline metrics

| Bucket | n | Net USDC | Gross | Fees | Funding | Win | PF_R | Avg R | Max DD_R |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Combined #72-#76 | 5 | +43.5866 | +48.9330 | 5.5145 | +0.1681 | 4/5 (80%) | 7.4444 | +0.4443R | 0.3447R |
| v8-origin #72-#73 | 2 | +21.0541 | +23.1632 | 2.2003 | +0.0912 | 1/2 (50%) | 1.7542 | +0.1300R | 0.3447R |
| v9-origin #74-#76 | 3 | +22.5324 | +25.7698 | 3.3142 | +0.0769 | 3/3 (100%) | inf/undefined (zero losses) | +0.6539R | 0R |

All 5 were shorts, all faded (`fd=1`); long count 0. Combined avg giveback 0.4773R; v9-origin avg giveback 0.5957R. PF_USD combined 6.5637.

## Exit reasons

| Exit reason | n | Net USDC | Peak R | Hold |
| --- | ---: | ---: | ---: | ---: |
| `desk_stale` | 1 | -7.8341 | 0.0991R (#72) | 90.08 min |
| `trailing_stop_loss` | 4 | +51.4207 | mean 1.1272R (range 0.6765-1.8729R) | 588.28 min total, avg 147.07 min |
| all other reasons | 0 | - | - | - |

Partial exits for #74 and #75 were single scale-outs, not separate exit reasons.

## Per-trade detail and anomalies

- **#72 ETH short (v8-origin, `desk:d75e3c37c4d5:sl=0.0185:fd=1`)**: opened 00:58:47 UTC at 1636.3, closed 02:28:52 UTC at 1645.3 via `desk_stale`; net -7.83411753 USDC (-0.3447R), gross -6.7563, fees 1.1086, funding +0.0308, hold 90.08 min, peak 0.099R, MAE 0.733R. Stale exit valid: hold >= 90 min and peak < 0.25R. Entry used v8 execute snapshot age 3.8 min (committee 2.6), mark 1629.9 inside zone [1620,1630], but fill 1636.3 landed 0.39% above zone top / above mark. This is the pre-v9 stale-snapshot/fill-outside-zone caveat already covered by the v9 freshness guard; stale exit itself followed knobs. Earlier #72 review note: `trade-review-2026-12-30-eth-short-72-7-8341-usdc-desk-stale--8f6124b2`.
- **#73 ENA short (v8-origin, `desk:d0189cb80627:sl=0.0389:fd=1`)**: opened 01:04:47 UTC at 0.13257, closed 05:27:57 UTC at 0.12934 via `trailing_stop_loss`; net +28.88822979 USDC (+0.6047R), gross +29.9195, fees 1.0917, funding +0.0605, hold 263.17 min, peak 0.7601R, MAE 0.1881R, giveback 0.1554R. Entry snapshot age 9.8 min at execute (committee 7.3), mark 0.13094 inside zone [0.1295,0.131], but fill 0.13257 was 1.24% above mark and 1.2% above zone top: exact pre-v9 UNI #68 stale-snapshot pattern, fixed by v9 guard (age 10 -> 2 min, refresh, fail closed, fill `open_rate` beside mark). Exit management valid: BE lock 02:59:15, trails 05:24-05:25, final stop 0.12922892, exit bar high 0.12945; no logic bug.
- **#74 JUP short (v9-origin, `desk:750c928f266d:sl=0.0120:fd=1`)**: opened 03:10:51 UTC at 0.20222; mark 0.20216, age 0.9 min, zone [0.202,0.204], fill 0.03% from mark; partial 3043 JUP at 0.19978 07:09:09 UTC, remainder 3043 at 0.20026 07:15:22 UTC via `trailing_stop_loss`; net +12.34913303 USDC (+0.8362R), gross +13.3892, fees 1.1016, funding +0.0615, hold 244.52 min, peak 1.1992R, MAE 0.6593R, giveback 0.3630R. Scale-out once at ~1.0R, post-scale stop in profit, final stop 0.20022698/DB 0.2002, exit bar high 0.20036. Knobs followed.
- **#75 AAVE short (v9-origin, `desk:06cf7e4f37dc:sl=0.0070:fd=1`)**: opened 06:17:53 UTC at 98.242; mark 98.237, age 0.9 min, zone [98.0,98.5], fill 98.242; partial 6.26 AAVE at 97.507 07:01:28 UTC, remainder 6.27 at 97.435 07:15:52 UTC via `trailing_stop_loss`; net +8.57277078 USDC (+0.9949R), gross +9.6610, fees 1.1035, funding +0.0153, hold 57.97 min, peak 1.8729R, MAE 0.6544R, giveback 0.8780R. Scale-out once at ~1.07R, post-scale stop in profit. Last logged stop 97.438509 vs DB final stop 97.39 (a tightening just under the stop-event logging threshold), exit bar high 97.392 triggered it; not a loosened-stop bug.
- **#76 NEAR short (v9-origin, `desk:2bcce59e534f:sl=0.0100:fd=1`)**: committee mark 2.636 (drift 0.001139) then execute used refreshed mark 2.6308, age 0.0, drift 0.0, zone [2.62,2.633], fill 2.631; opened 09:13:01 UTC, closed 09:35:37 UTC at 2.6252 via `trailing_stop_loss` (BE lock only; peak 0.6765R < 0.7R trail arm); net +1.61053552 USDC (+0.1305R), gross +2.7196, fees 1.1091, funding 0, hold 22.61 min, peak 0.6765R, MAE 0.2281R, giveback 0.5460R; BE stop 2.6246856/DB 2.6246, exit bar high 2.6253. v9 refresh/guard worked.

## Counterfactual and forward paths

Hyperliquid 1m archive had complete forward bars for all five coins through +60 min (archive last times ~13:24-13:28 UTC); `archive_watch.json` jobs empty and seen includes #72-#76; no missing bars.

| Trade | Horizon | Low | High | Last close | Signed favorable | Max adverse |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| #72 ETH (short, exit 1645.3) | +30m | 1641.6 | 1651.9 | 1648.7 | 0.1222R | 0.2180R |
| #72 ETH | +60m | 1638.9 | 1651.9 | 1640.4 | 0.2114R | 0.2180R |
| #73 ENA (short, exit 0.12934) | +30m | 0.12865 | 0.12982 | 0.12887 | 0.1338R | 0.0931R |
| #73 ENA | +60m | 0.12762 | 0.12982 | 0.12769 | 0.3335R | 0.0931R |
| #74 JUP (short, exit 0.20026) | +30m | 0.20035 | 0.20211 | 0.20210 | -0.0371R | 0.7624R |
| #74 JUP | +60m | 0.19945 | 0.20211 | 0.19996 | 0.3338R | 0.7624R |
| #75 AAVE (short, exit 97.435) | +30m | 97.449 | 98.0 | 98.0 | -0.0204R | 0.8216R |
| #75 AAVE | +60m | 96.842 | 98.11 | 96.972 | 0.8623R | 0.9815R |
| #76 NEAR (short, exit 2.6252) | +30m | 2.62 | 2.6486 | 2.64 | 0.1976R | 0.8894R |
| #76 NEAR | +60m | 2.62 | 2.6604 | 2.6531 | 0.1976R | 1.3379R |

Negative signed favorable means the short never traded below its exit in that window (#74 +30m, #75 +30m). For #72, the stale exit came before a +60m dip to 1638.9 (0.21R favor) but also a 0.22R adverse bounce.

## Anomaly pass

- #72: no logic bug. `desk_stale` preconditions met (90.08 min, peak 0.099R < 0.25R); loss followed the knobs. Entry fill/zone caveat is the pre-v9 pattern already fixed by the v9 freshness guard (memory `desk-fix-2026-12-30-freshness-guard-closes-uni-68-stale-snap-ae59f010`).
- #73: no new logic bug. Exit and scale path followed the knobs; entry used a 9.8 min snapshot and filled 1.24% above mark, same pre-v9 UNI #68 pattern already closed by v9. Do not apply further changes.
- #74/#75/#76: v9 entries clean (age 0.9/0.9/0.0 min; fills beside live marks and inside zones), scale-outs once each with post-scale stops in profit, all stops ratcheted tighter. No envelope violation: 5x leverage <= desk 5x and exchange max, margins ~245.6-246.8 USDC (well under 10% equity), no side/position limit or side != faded side issue.
- No logic bug found. Report is descriptive only (<30 closed trades); no recommendation to change knobs.

## Epoch record

- **Active Epoch 001 v9** (opened 2026-12-30 PST; card `user_data/desk/epochs/epoch-001.md`): n = 3 valid closed round trips (#74-#76), all wins (3/3, 100%), PF_R infinite/undefined (zero losing trades), net +22.5324 USDC, avg R +0.6539R, max DD_R 0, avg giveback 0.5957R. Decision: descriptive only at n=3; no threshold read, no sizing change, no knob change; keep collecting toward review at n=100 or 6 weeks. #72-#73 are v8-origin and excluded from the v9 count.
- **Archived Epoch 001 v8** (card `user_data/desk/epochs/archive/epoch-001-v8.md`): full v8-origin closed set #69-#73 had n=5, net -44.8398 USDC, gross -39.8135, fees 5.1174, funding +0.0912, win 1/5 (20%), PF_R 0.1714, avg R -0.5848R, max DD_R 3.5289R, avg giveback 0.8379R. Overnight v8-origin subset #72-#73: n=2, net +21.0541 USDC, win 1/2, PF_R 1.7542, avg R +0.1300R, max DD_R 0.3447R.
- Desk state at review: day 2026-12-31, `day_start_equity` 9866.71472147, `daily_locked` false.
