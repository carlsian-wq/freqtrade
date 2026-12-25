# AGENTS.md - freqtrade AI perps desk

Project-local rules. They add to the workspace root `AGENTS.md`, which still
applies.

## Operations doc - keep it current (required)

- `FT-OPERATIONS.md` is the single place for every command a user or scheduled
  task can run: bot startup and switches, desk brain CLI, candle archive,
  scheduler install/remove, validation and tests.
- When you add, rename or remove an operational command, CLI switch, port,
  path or scheduled task, update `FT-OPERATIONS.md` in the same change and add
  a `CHANGELOG.md` entry.
- Keep these in sync across files:
  - REST port `8080` -> `user_data/config.json`, `FT-OPERATIONS.md`
  - Archive task `Desk_HL_1m_Archive` (daily 04:20) -> `scripts/install_hl_1m_archive_task.ps1`, `FT-OPERATIONS.md`
  - Archive watch task `Desk_Archive_Watch` (every 1 minute) -> `scripts/install_desk_archive_watch_task.ps1`, `FT-OPERATIONS.md`
  - Archive path `user_data/data/archive/hyperliquid/1m/` -> `scripts/hl_1m_archive.py`, `FT-OPERATIONS.md`
  - Risk envelope (5x, 10% equity margin, 4 positions, 2.5% risk) -> `desk/risk.py`, `desk/config.py`, `FT-OPERATIONS.md`
  - Dashboard port `8510` -> `dashboard.py`, `FT-OPERATIONS.md`

## Project layout

- `desk/` - external desk brain (agents pipeline, risk guard, journal, FT REST client).
- `.opencode/agents/desk-*.md` - OpenCode agent definitions, one per desk role.
- `user_data/strategies/DeskStrategy.py` - inert signal layer; the brain forces trades.
- `scripts/hl_1m_archive.py` (+ `.ps1`, installer) - Hyperliquid 1m archive.
- `desk/archive_watch.py` and `scripts/run_desk_archive_watch.ps1` - refresh one coin when a desk trade closes, and again after the forward horizon.
- `tests/desk/` - desk brain tests.

## Conventions

- Runtime: Windows 11, PowerShell 7, venv at `venv\`, Python 3.12.
- Docs after every change: `CHANGELOG.md` (Pacific timestamp), `STARTUP.md`
  for setup, `FT-OPERATIONS.md` for commands.
- Secrets: `env/.env` or environment variables only. Never commit keys,
  `config*.json` or trade databases.
- The bot runs in dry-run until the operator explicitly enables live trading.
- Do not modify the upstream Freqtrade core for desk features. Add under
  `desk/`, `user_data/` or `.opencode/`.
