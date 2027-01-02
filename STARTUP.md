# STARTUP - AI-assisted crypto perps desk on Freqtrade

Command reference for everything runnable: `FT-OPERATIONS.md`.

## Environment

- Windows 11, PowerShell 7.
- Python 3.12.10 with a local venv at `venv\`.
- Activate: `.\venv\Scripts\Activate.ps1`
- Install or refresh: `.\venv\Scripts\python.exe -m pip install -e .` then `.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt`
- Verify: `.\venv\Scripts\freqtrade.exe --version`

## Tests

`.\venv\Scripts\python.exe -m pytest tests/test_misc.py -q`

## Architecture decisions (2026-12-12)

- Venue: Hyperliquid perpetual futures. API key lives in environment variables only.
- Agents gate every trade (agree or veto) before execution.
- The decision brain is external and drives the bot through the Freqtrade REST API.
- Risk envelope: max 5x leverage per position (also capped at the pair's Hyperliquid exchange maximum), max 10% of equity as total margin, max 4 concurrent positions, max 2.5% risk per trade.
- Backtests include fees and funding; Hyperliquid fees are 0.015% maker and 0.045% taker.
- Agent roster: market scanner, setup technician, backtester, risk committee, news/social sentiment analyst, executor.

## Configuration

- Bot config: `user_data/config.json` (gitignored).
- Hyperliquid USDC-margined perpetual futures, isolated margin, dry-run wallet 10000 USDC.
- Pair whitelist: `BTC/USDC:USDC`, `ETH/USDC:USDC`, `SOL/USDC:USDC`.
- REST API for the external brain: `http://127.0.0.1:8080/api/v1` (username `desk`, password in the config).
- Validate: `.\venv\Scripts\freqtrade.exe show-config -c user_data/config.json`
- Check pairs/markets: `.\venv\Scripts\freqtrade.exe test-pairlist -c user_data/config.json`
- Live exchange keys are never stored in config; use `FREQTRADE__EXCHANGE__WALLETADDRESS` and `FREQTRADE__EXCHANGE__PRIVATEKEY`.

## Strategy

- `user_data/strategies/DeskStrategy.py`: inert signal layer. It produces no entries or exits; the external brain forces trades over REST. Leverage is capped at 5x and each pair's exchange maximum, and a -10% guard stoploss protects against liquidation.
- `desk_signal_flip` is skipped for faded entries (`fd=1`) and needs a completed 5m candle opened at or after entry; it fails closed without usable entry/time timestamps.
- Managed stops: at 0.5R peak the stop locks breakeven + round-trip fees (0.09%) + a 0.15% slippage cushion + accrued funding cost per unit (`funding_fees`; rebates ignored). The lock tightens on each update as more funding accrues but never sits more than 0.5R past entry (and stays inside the excursion on very tight stops); at 0.7R it trails by max(0.45% of peak, 1x ATR). Every stop change appends to `user_data/desk/stop_events.jsonl` with accrued `funding_fees` (v8+).
- List: `.\venv\Scripts\freqtrade.exe list-strategies -c user_data/config.json`

## Candle archive

- `scripts/hl_1m_archive.py` appends Hyperliquid 1-minute candles for the pair whitelist.
- Files: `user_data/data/archive/hyperliquid/1m/{COIN}.parquet`, `_manifest.json`, `_archive.log`, `_archive.lock`.
- A run drops the still-forming minute, merges the manifest per coin, and holds `_archive.lock` so two refreshes cannot write at once. Exit code 2 means the lock was busy.
- Run: `.\venv\Scripts\python.exe scripts\hl_1m_archive.py`
- Self-test: `.\venv\Scripts\python.exe scripts\hl_1m_archive.py --self-test`
- One coin: `.\venv\Scripts\python.exe scripts\hl_1m_archive.py --coins SUPER`
- Daily task installer: `scripts\install_hl_1m_archive_task.ps1` registers `Desk_HL_1m_Archive` at 04:20.
- Closed desk trades: `.\venv\Scripts\python.exe -m desk archive-watch --once` refreshes that coin after the close minute and again 30 minutes later. `Desk_Archive_Watch` is installed on BOT-HOUSE as SYSTEM, every minute, hidden. Installer: `scripts\install_desk_archive_watch_task.ps1` (`-RunAsSystem` when elevated).

## Secrets

- Hyperliquid keys live in `env/.env` (gitignored): `HYPERLIQUID_PRIVATE_KEY`, `HYPERLIQUID_ADDRESS`.
- Freqtrade reads `FREQTRADE__EXCHANGE__PRIVATEKEY` and `FREQTRADE__EXCHANGE__WALLETADDRESS`; map them in the start wrapper when going live. Dry-run needs no keys.

## Desk brain

- Package: `desk/` (CLI `python -m desk <command>`).
- Commands: `ping`, `scan`, `cycle`, `schedule`, `backtest`, `review --pair --side`, `report`, `submit --pair --side --stop --leverage [--margin] [--dry-run]`, `journal`, `journal archives`, `journal check --include-archive`, `journal rotate [--dry-run] [--reason threshold|rules] [--force]`, `archive-watch [--once]`, `status`.
- Journal: `user_data/desk/journal.jsonl` (gitignored). Completed Pacific days past the 2,500-line threshold, and older rules versions, rotate into `user_data/desk/archive/journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl`. Missing `rules_version` counts as v1; new rows are v10 since the 2027-01-01 technician/backtester contract fix (technician targets[0] >= 1R from the entry-zone midpoint with no repo tools; backtester replies must match the full 25-key shape with pair/side or fail closed as a `backtest` error and `backtester` veto; v9 was the 2026-12-30 freshness guard fix: snapshot `archive_age_min` measured from the last closed 1m bar, `DESK_MAX_SNAPSHOT_AGE_MIN` default lowered 10 -> 2 minutes with a per-coin refresh before technician/execute, `trade_context` records the live pre-execute mark next to fill `open_rate`, UNI #68 follow-up; v8 was the 2026-12-30 funding-aware BE lock, accrued funding cost added to the 0.5R lock, SUPER #65 follow-up; v7 was the 2026-12-29 BE-lock slippage cushion widening 0.05% -> 0.15%, HYPE #60 follow-up; v6 was the 2026-12-28 pre-execute entry guard; v5 was the 2026-12-27 review-time deterministic entry guard; v4 was the 2026-12-27 backtest-guardrail / funding / scout-JSON fix; v3 was the 2026-12-25 fade-skip / exchange-leverage fix; v2 was the 2026-12-23 BE-lock restart). The active epoch card is `user_data/desk/epochs/epoch-001.md` (Epoch 001 v10, count reset 2027-01-01 after the technician/backtester contract fix); superseded cards live in `user_data/desk/epochs/archive/`. Recent reads span archives automatically.
- Entry guard: before and after the technician, the review checks the pair's 1m snapshot (`archive_age_min <= DESK_MAX_SNAPSHOT_AGE_MIN`, default 2 minutes since the last closed 1m bar) with one per-pair archive refresh if stale/missing, then rejects a missing/invalid `entry_zone` or a mark more than `DESK_MAX_ENTRY_ZONE_DRIFT` (default 0.5%) outside the zone. Passing setups carry mark/age/zone/drift into the committee prompt and `trade_context`. Immediately before `forceenter`, `execute()` repeats the stale-snapshot check with one refresh and, for a cycle setup, the zone-drift and first-target-R checks against the live mark; a block is journaled as `risk/blocked` with `guard_status` and `check: before_execute`. The execute row keeps the live `market` mark beside the fill `result`, and `trade_context` records the live pre-execute mark next to the fill `open_rate` (v9+).
- Dashboard: `dashboard.py` on port 8510 (`streamlit run dashboard.py --server.port 8510`).
- Agent health: `python -m desk agent-check [--apply]` probes the models in `desk/agent_models.json` and swaps offline ones; scheduled cycles run it first (`--ensure-agents`). Whole-roster profiles are `--subscribed`, `--openfree`, `--nvidia`, `--google` and `--mixmodel` (add `--apply` to write; without it only reports).
- Agent retries: analysis stages fall back to the next model in `desk/agent_models.json` on a timeout or error (180s per attempt, max 3); the executor never retries.
- Agent sessions: titled `desk <stage> <pair>` and visible in the OpenCode sidebar for manual runs; the scheduled runner archives them (`DESK_ARCHIVE_SESSIONS`). Progress lines print to stderr.
- Backtest analytics: `desk/analytics.py` adds walk-forward stability and seeded Monte Carlo to every backtest result, and a 1h regime label (trend_up / trend_down / range) to every market snapshot. Before sentiment and committee, the orchestrator drops a setup when profit factor is below 1, Sharpe is not positive (missing values fail closed), walk-forward is fragile, or Monte Carlo P(profit) is below 60%. The backtester prompt carries the full 25-key output shape and requires copying the command's JSON verbatim; `Orchestrator.backtest_contract_problem` validates the reply (required keys, matching pair/side, nested shapes) and fails closed as a journal `backtest` error with a veto at the `backtester` stage.
- Technician contract: `.opencode/agents/desk-technician.md` requires `targets[0]` to pay at least 1R from the entry-zone midpoint (fade mirrors only `targets[0]`, so the distance is unchanged) and to reject with `valid: false` when no realistic 1R target exists. The prompt also forbids repository/code tools (`glob`, `grep`, `read`, `shell`, `execute`), matching the scout's no-repo clause.
- Backtest funding: Hyperliquid funding history is paginated across the 500-row API cap and millisecond timestamps are floored to the hour before reindexing, so the `user_data/data/hyperliquid/futures/*-1h-funding_rate.parquet` cache holds real rates instead of mostly constant fallback fills.
- Agent JSON repair: when strict parsing fails, `desk/orchestrator.py` retries once after inserting missing commas, a missing closing brace before the next candidate object, or removing trailing commas; both 2026-12-26/27 malformed scout outputs now parse.
- Backtest sample: runs pool the setup geometry across up to 6 watchlist pairs (`--basket`, default 6) in one freqtrade run, so the 30-trade committee bar is reachable; `--basket 1` disables pooling.
- Risk guard: 5x leverage (capped at each pair's exchange maximum; rejected if the cap cannot be resolved), 10% of equity as total margin (split over 4 slots), 4 positions (max 2 per side), 2.5% risk per trade.
- Agent definitions: `.opencode/agents/desk-*.md`.

| Agent | Role | Free model (current `--nvidia` assignment) |
|-------|------|--------------------------------------------|
| `desk-scout` | market scan and ranking | Laguna XS 2.1 (nvidia) |
| `desk-technician` | setup, entry, stop, targets | Nemotron 3.5 Super VL 120B A12B (nvidia) |
| `desk-backtester` | strategy encode and backtest | Nemotron 3.5 Lightning 30B (nvidia) |
| `desk-sentiment` | news and social score | Nemotron 3 Nano Omni (nvidia) |
| `desk-committee` | agree or veto | Nemotron 3.5 Super VL 120B A12B (nvidia) |
| `desk-executor` | submit the approved plan | Nemotron 3 Nano Omni (nvidia) |

## Next steps

- Fill the committee's account-state and sentiment inputs (news sources).
- Run a full `desk review` cycle now that the backtester is deterministic.
- Add a reviewer agent that reads the decision journal after closed trades.
