---
title: >-
  Trade review 2026-12-25 08:10 PST: SUPER short 33 closed 32s after entry by
  desk_signal_flip on a fade
tags:
  - freqtrade
  - desk
  - trade-review
  - super
  - signal-flip
lifecycle: permanent
createdAt: '2026-12-25T16:19:49.305Z'
updatedAt: '2026-12-25T17:59:51.981Z'
role: review
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-stale-never-ran-because-use-exit-signal-was-false-c8e68603
    type: related-to
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: trade-review-2026-12-25-09-48-pst-super-short-34-stopped-1r--92ee925b
    type: related-to
memoryVersion: 1
---
Single-trade review. Dry run, rules v2, fd=1. Trade 33 was the only trade opened after the 07:04 PST (15:04 UTC) bot restart and the first live use of custom_exit (use_exit_signal now True).

Facts from tradesv3.dryrun.sqlite (trade 33, orders 76-77), journal cycle 9920a1e39b84, and stop_events.jsonl.

- SUPER/USDC:USDC short, 7,269 SUPER, 3x, margin 248.1152 USDC, tag desk:9920a1e39b84:sl=0.0150:fd=1.
- Opened 2026-12-25 16:09:41.778 UTC (08:09:41 PST) at 0.1024. Closed 16:10:13.428 UTC (08:10:13 PST) at 0.10232.
- exit_reason desk_signal_flip. Realized -0.08812936 USDC: gross +0.58152, open fee 0.33495552, close fee 0.33469384. Hold 31.65 seconds. Max_rate 0.10254 (MAE -0.091R), min_rate 0.10219 (peak 0.137R). Only stop event: initial 0.103936 at 16:09:42; never hit.
- Desk at entry: technician long 0.1010-0.1020, 1.5% stop, target 0.1107, confidence 0.68; fade applied to short 0.101-0.102, target 0.0923. Backtest 76 trades, PF 1.26, expectancy +0.315%, max DD 0.46%, Sharpe 2.23, low_sample false. Sentiment 0.0. Committee agree 0.6 at 5.0x. Risk approved 5.0x, margin 248.129, risk 18.6097, no violations. Fill 0.1024.

Why it closed: the 16:05 five-minute candle closed at 16:10:00 with EMA9 0.10177 > EMA21 0.10175 and close 0.10233 > EMA21, which is bullish/against the short. At 16:10:12 custom_exit checked r_now <0.25 (about +0.06R) and peak <0.7R and returned desk_signal_flip. The trade opened 19 seconds before that 5m candle closed, so the candle evaluated was almost entirely pre-entry.

Assessment: the guard fired per its written thresholds (5m EMA9/21 against, R<0.25, peak<0.7), but it is a logic mismatch for fade entries. The fade deliberately trades against the technician setup and its EMA structure, so the guard can exit a fresh fade at the first candle close. There is no minimum hold and no comparison to the EMA state at entry. Recommend skipping desk_signal_flip for fd=1 tags, or requiring the 5m EMA state to flip relative to entry plus at least one full 5m candle after entry. Do not apply until asked.

Secondary: Hyperliquid caps SUPER at 3x (limits.leverage.max=3, maxLeverage=3). Committee/risk approved 5x, so Freqtrade's strategy leverage() capped the trade at 3x. Actual notional 744.35 and actual stop risk about 11.16 USDC, vs the approved 5x plan of 1,240.6 notional and 18.61 risk. Conservative but an approval/fill mismatch; cap plan leverage at the exchange max in the committee/risk step.

No files changed, no restart. Epoch-001 stays open. Descriptive only (one trade).
