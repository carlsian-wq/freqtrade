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
updatedAt: '2026-12-23T20:11:00.790Z'
role: summary
alwaysLoad: false
project: github-com-freqtrade-freqtrade
projectName: freqtrade
relatedTo:
  - id: windows-console-utf-8-rules-for-the-freqtrade-desk-cli-2b3a822b
    type: related-to
  - id: opencode-update-breaks-the-cli-shim-every-desk-agent-appears-82cf4d99
    type: related-to
    vaultPath: 'C:\Users\c_sia\mnemonic-vault'
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: deterministic-bot-trade-management-inventory-hyperliquid-bot-d5f9ec22
    type: related-to
  - id: desk-agent-timeout-overlap-shared-opencode-service-keeps-gen-78fe9359
    type: related-to
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: desk-cycle-concurrency-and-hyperliquid-429s-cycle-lock-backt-9469a265
    type: related-to
  - id: desk-cycle-scheduled-task-on-bot-house-and-why-non-elevated--ae618f64
    type: related-to
  - id: trade-review-2026-12-23-wld-short-1-19r-clean-pump-short-1-4-175d20dd
    type: related-to
memoryVersion: 1
---
# Freqtrade AI perps desk - build state (updated 2026-12-13)

Project root: `C:\Users\c_sia\Documents\GitHub\freqtrade`. An upstream Freqtrade clone repurposed into an AI-assisted crypto perpetuals trading desk on Hyperliquid. Windows 11, PowerShell 7, venv at `venv\` (Python 3.12.10, freqtrade 2026.11-dev-a6456ff8d).

## Architecture decisions

- Venue: Hyperliquid USDC-margined perpetual futures, isolated margin, dry-run only.
- Agents gate every trade; the external brain drives the bot through the REST API on port 8080 (now bound to 0.0.0.0 for the LAN).
- Risk envelope: max 5x leverage per position, max 10% of equity as total margin split over 4 slots, max 4 positions, max 2.5% risk per trade.
- Fees: Hyperliquid 0.015% maker, 0.045% taker. Funding comes from Hyperliquid hourly funding history.
- Market-anchored scan schedule in Pacific time, DST-aware: US open -1h and +1h on weekdays (05:30/07:30 PT), Tokyo open +1h (Sun-Thu 17:00 PST; 18:00 PDT), Tokyo Monday pre-open (Sunday 15:00 PST; 16:00 PDT).

## Components

- `user_data/config.json` (gitignored): Hyperliquid futures dry-run, USDC stake, `tradable_balance_ratio: 0.1`, `force_entry_enable: true`, API server on `0.0.0.0:8080`.
- `user_data/strategies/DeskStrategy.py`: inert signals (the brain forces trades), 5x leverage cap, -10% guard stop, and a `custom_stoploss` that parses `sl=` from the entry tag and holds the approved fixed stop.
- `scripts/hl_1m_archive.py` (+ `.ps1` + installer): 1m parquet archive. Task `Desk_HL_1m_Archive` runs daily 04:20 as SYSTEM (survives reboot without login) and covers pair whitelist plus watchlist.
- `watchlist.json`: 42 Hyperliquid perps, scanned with `desk scan --watchlist`.
- `desk/` package: config, risk, journal, ft_api, market, screen, agent_runner, orchestrator, backtest, report, schedule, watchlist.
- `.opencode/agents/desk-*.md`: scout (DeepSeek V4.1 Flash Free), technician (DeepSeek V4.1 Flash Free), backtester (SubQ Savant 1.4 Free #max), sentiment (MiMo-V2.6-Flash Free), committee (Muse Ember 1.1 Free #max), executor (Nemotron 3.5 Lightning Free).
- `dashboard.py` + `requirements-desk.txt`: Streamlit dashboard on port 8510 (8509 is brk-out-bot). Tabs: Open trades, Closed trades, Desk journal. 30s auto-refresh, Pacific timestamps.
- Docs: `CHANGELOG.md`, `STARTUP.md`, `FT-OPERATIONS.md`, `AGENTS.md`.

## Commands

```powershell
.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy
.\venv\Scripts\python.exe -m desk scan --watchlist
.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh [--submit]
.\venv\Scripts\python.exe -m desk schedule --list
.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.02 --entry-low 47550 --entry-high 47750 --target 48264
.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long
.\venv\Scripts\python.exe -m desk report
.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8510
.\venv\Scripts\python.exe -m pytest tests\desk -q
```

## Key fixes during the build

- Agent prompts were truncated to the first line because opencode was launched through its `.cmd` shim via `cmd.exe`. `desk/agent_runner.py` now resolves the shim to `opencode-cli.exe` and runs it directly.
- Agent shell commands get `venv\Scripts` prepended to PATH.
- Scout consistency: a deterministic screen (24h move >= 1%, range >= 1.5x ATR, archive age <= 25h, volume > 0) picks candidates; the scout only writes thesis and invalidation and cannot add or drop pairs.
- Backtest timeframe is automatic (5m at 30+ archive days, 15m at 7+, else 1h) and merges the 1m archive with a direct Hyperliquid fetch of up to 5000 candles per timeframe (1h is about 208 days), with real funding.
- Backtesting is a deterministic module (`desk backtest`); the backtester agent only calls it. Its shell permission is `*desk backtest*`.

## Verified state (2026-12-13 morning)

- venv installed; 63 desk tests pass.
- API reachable on the LAN at `http://10.0.0.200:8080` (ping pong); dashboard at `http://10.0.0.200:8510`; FreqUI installed.
- Watchlist scan: 42 pairs in roughly 40-70s, candidate set identical across runs (DYM short, JUP long, UNI long at 08:13).
- Full cycle: about 5.4 minutes for 3 candidates, all vetoed on low sample or negative expectancy; no order submitted. The paper order path was tested manually (trade #1, 5x, 50 USDC margin) and cleaned up.
- Next unattended test: the Desk_Cycle task at 15:00 PST.

## Open items

- Sentiment web search returns HTTP 402, so the sentiment agent scores neutral until a search or news provider is available.
- The committee vetoes while the archive is small; the screen thresholds and 30-trade minimum are the dials.
- The first unattended SYSTEM task run still needs to prove that opencode can reach the user config.
- No reviewer agent yet for post-trade learning from the journal.
