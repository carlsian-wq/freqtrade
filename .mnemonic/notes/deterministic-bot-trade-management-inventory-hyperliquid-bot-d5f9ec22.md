---
title: 'Deterministic bot trade-management inventory (hyperliquid-bot, brk-out-bot)'
tags:
  - freqtrade
  - desk
  - trade-management
  - hyperliquid-bot
  - brk-out-bot
  - borrowable
lifecycle: permanent
createdAt: '2026-12-19T23:38:40.532Z'
updatedAt: '2026-12-19T23:38:41.681Z'
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
memoryVersion: 1
---
# Deterministic bot trade-management inventory

Reviewed read-only on 2026-12-19: `hyperliquid-bot/live_engine.py` (1h trend; helpers in `scalp_exit_logic.py`), `hyperliquid-bot/swing_engine.py` (4h Donchian/pullback; `donchian_strategy.py`), `brk-out-bot/main.py` (CLI wrapper -> `brk_out/core`), plus the two trade-analysis SKILL.md files.

## Already in the freqtrade desk

- DeskStrategy: BE+fees at 0.5R, trail at 0.7R (now max of 0.45% and 1xATR), 7R TP, trail never through mark, R frozen from initial stop; stale (90m, peak<0.25R), max-hold (48h, peak<0.5R), EMA flip (R<0.25, peak<0.7), BTC 1h reversion (120m, R<-0.15), -1.2R backstop, 50% scale at 1R, BE floor after scale, stop_events (event/mae_r/atr).
- Desk: daily-loss lock (desk_state.json, 3% of UTC baseline, one-shot resume), residual-R caps (8 total, 4 per side), pair+side loss cooldown 60m, mark-through-stop skip, per-candidate exception isolation, close sync, trade_context snapshots.
- Skill: `.opencode/skills/desk-trade-analysis/SKILL.md` (report-only closed-trade review).

## Best not-yet-ported ideas

live_engine.py:

- Per coin+side cooldown/ban state that survives restarts; stop cooldown only on a losing hard stop, TP cooldown only on a hard TP (never trail/scale).
- Toxic-coin pause (N hard stops in a lookback -> ban days), hard-stop budget per day, anti-scrape full-close throttle, same-side alt concentration cap.
- Sizing: notional = equity x risk% / stop%, capped by max_risk_usd and max_size_usd, min-notional floor, live equity only.
- Daily PnL persisted across restarts; breaker evaluated every cycle even with zero candidates.
- Live entry reconciliation on ambiguous network errors (check the exchange book before retrying).
- Rank entries by |signal strength| when slots are scarce; throttle log/Telegram per block reason.

swing_engine.py:

- Persist frozen initial_stop + atr_at_entry + peak_r/mae_r per position; classify stop type on close.
- Daily lock with midnight reset, FORCE RESUME flag, sticky across restart.
- Mark-inclusive extremes and entry-candle exclusion for stop checks.
- Pre-entry skip when the mark already blew through the stop (un-mark the signal bar so it can retry).
- State merge that never clobbers human/kill-switch keys.

brk-out-bot:

- Initial stop: structural band -> ATR fallback -> 2xATR cap -> fee widening so 1R is net.
- Portfolio caps in residual-R units (open R, correlated R, same-side).
- Drawdown-proportional size shrink (1.0 -> 0.25 toward 12% DD).
- Entry halts: 3% daily loss, 12% drawdown, max open R, persisted.
- Asymmetric cooldowns (3 bars after a loss, 0 after a win, judged on net PnL).
- Chase rejection (>0.25 ATR through the band); daily ADX regime gate; ATR percentile band 0.10-0.99.
- Skip only the losing channel's next breakout, not the whole symbol.

## Do NOT copy

- Fee double-charging (2x slippage + 2x explicit fee per round trip) - keep one taker fee per side.
- Non-atomic state writes; silent corrupt-state reset to fresh equity.
- Realized-only drawdown/daily-loss accounting (known caveat).
- Pair-wide cooldowns; swing/brk-out model no perp funding at all.
