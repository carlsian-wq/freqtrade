---
title: 'Freqtrade AI perps desk: build state'
tags:
  - freqtrade
  - ai-perps-desk
  - hyperliquid
  - opencode
  - backtest
lifecycle: permanent
createdAt: '2026-12-13T05:48:31.597Z'
updatedAt: '2026-12-13T05:48:31.597Z'
role: summary
alwaysLoad: false
project: github-com-freqtrade-freqtrade
projectName: freqtrade
memoryVersion: 1
---
# Freqtrade AI perps desk - build state (2026-12-12)

Project root: `C:\Users\c_sia\Documents\GitHub\freqtrade`. An upstream Freqtrade clone repurposed into an AI-assisted crypto perpetuals trading desk on Hyperliquid. Windows 11, PowerShell 7, venv at `venv\` (Python 3.12.10).

## Architecture decisions

- Venue: Hyperliquid USDC-margined perpetual futures, isolated margin.
- Agents gate every trade (agree/veto) before execution.
- The decision brain is external and drives the bot through the Freqtrade REST API on `127.0.0.1:8080`.
- Risk envelope: max 5x leverage per position, max 10% of equity as total margin, max 4 open positions, max 2.5% equity risk per trade.
- Fees in backtests: Hyperliquid 0.015% maker, 0.045% taker. Funding uses Hyperliquid hourly funding history.

## Components built

- `user_data/config.json` (gitignored): Hyperliquid futures dry-run, USDC stake, `tradable_balance_ratio: 0.1`, API server on port 8080.
- `user_data/strategies/DeskStrategy.py`: inert signal layer (no entries or exits; the brain forces trades), 5x leverage cap, -10% guard stoploss.
- `scripts/hl_1m_archive.py`, `scripts/hl_1m_archive.ps1`, `scripts/install_hl_1m_archive_task.ps1`: Hyperliquid 1m parquet archive under `user_data/data/archive/hyperliquid/1m/`. Scheduled task `Desk_HL_1m_Archive` runs daily at 04:20 as SYSTEM on BOT-HOUSE, so it survives reboots without login.
- `watchlist.json`: 42 Hyperliquid perps. `desk scan --watchlist` scans them; the archive covers pair whitelist plus watchlist.
- `desk/` brain package: config, risk, journal, ft_api, market, agent_runner, orchestrator, backtest, report, watchlist.
- `.opencode/agents/desk-*.md`: scout (DeepSeek V4.1 Flash Free), technician (DeepSeek V4.1 Flash Free), backtester (SubQ Savant 1.4 Free), sentiment (MiMo-V2.6-Flash Free), committee (Muse Ember 1.1 Free), executor (Nemotron 3.5 Lightning Free).

## Commands

```powershell
.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy
.\venv\Scripts\python.exe -m desk scan --watchlist
.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.02 --entry-low 47550 --entry-high 47750 --target 48264
.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long
.\venv\Scripts\python.exe -m desk report
.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --dry-run
.\venv\Scripts\python.exe -m pytest tests\desk -q
```

## Key fixes during the build

- Agent prompts were truncated to the first line because opencode was launched through its `.cmd` shim via `cmd.exe`. `desk/agent_runner.py` now resolves the shim to `opencode-cli.exe` and runs it directly. This was the root cause of agents claiming "no data provided".
- Backtester shell permission was broadened to `*desk backtest*`.
- `desk backtest` writes Freqtrade futures data (strategy timeframe, plus 1h futures/mark and funding candles) and merges the 1m archive with a direct Hyperliquid fetch of up to 5000 candles per timeframe (1h is about 208 days), so newly listed coins still get a real sample.
- `desk report` renders a plain-English brief for poor-eyesight terminal use.

## Current state and open items

- Full `desk review` runs end to end: the technician uses archive data, the deterministic backtest runs, and the committee usually vetoes on low sample (under 30 trades) or neutral sentiment.
- Sentiment web search currently fails with HTTP 402, so the sentiment agent scores neutral until a search or news provider is available.
- The bot runs dry-run only. Live trading is not enabled, and `force_entry_enable` is not set in the config yet (needed for REST forced entries).
- Docs: `CHANGELOG.md`, `STARTUP.md`, `FT-OPERATIONS.md`, `AGENTS.md`.
