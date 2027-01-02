# HANDOFF - Set up the AI perps desk on a new machine

You are an OpenCode agent working for a new operator. She is technical but new
to OpenCode and GitHub Desktop, and she has no Hyperliquid API key yet. The goal
is a working **paper-trading desk** that uses only public market data, so she
can watch the agents make decisions without risking anything.

The desk was built on another machine (Windows 11, PowerShell 7). This document
carries everything needed to reproduce it. Work through it in order, verify
each step, and do not skip the smoke tests at the end.

---

## 0. Ground rules (read first)

1. **Paper only.** The bot must run with `dry_run: true`. Never enable live
   trading, never ask for a private key or seed phrase, never move funds.
2. **Do not modify the Freqtrade core.** Every desk feature is additive:
   `desk/`, `user_data/strategies/DeskStrategy.py`, `scripts/`, `.opencode/agents/`,
   `dashboard.py`, and the docs.
3. **Never commit secrets or generated files.** `user_data/config.json`,
   `env/.env`, `user_data/desk/journal.jsonl`, `user_data/data/` and
   `user_data/backtest_results/` are local-only (see `.gitignore`).
4. **Verify, do not assume.** After each step run the check shown. If a step
   fails, read the error and fix that step - do not reinstall everything.
5. If a choice is ambiguous, prefer the smaller, reversible option and tell the
   operator what you chose.

---

## 1. What you are building

An AI-assisted crypto perpetuals trading desk on top of
[Freqtrade](https://github.com/freqtrade/freqtrade):

- The **Freqtrade bot** holds the exchange connection and the order engine
  (dry-run for now), and exposes a REST API on port 8080.
- The **desk brain** (`desk/` package) is an external Python process that
  scans markets, asks a team of **OpenCode agents** to analyze setups,
  backtests them, and submits approved orders through the REST API.
- A **Streamlit dashboard** (`dashboard.py`, port 8510) shows open trades,
  closed trades and the decision journal.

Agent pipeline per candidate pair: **scout** (thesis) -> snapshot freshness
check (1m archive age since the last closed bar <= 2m, or refresh that pair
once and reject if still stale) -> **technician** (entry/stop/targets) ->
deterministic pre-entry
guards (fresh post-technician snapshot, valid entry zone, mark inside/near
the zone within 0.5% drift, side-slot cap, stop under 0.25 ATR, first target
under 1R, mark already through the stop) -> **backtester** (deterministic
Freqtrade backtest) -> **sentiment** (news/social score over headlines the
desk pre-fetches) -> **committee** (agree or veto; prompt carries the mark,
snapshot age, zone and drift) -> risk guard -> pre-execute guard (fresh 1m
snapshot, zone drift and first-target R rechecked immediately before
`forceenter`; the execute row keeps the live mark beside the fill result and
`trade_context` records the live pre-execute mark next to the fill
`open_rate`) -> **execute** (submits through the Freqtrade REST API;
deterministic and never retried). The technician's
setup is faded (side mirrored) when `DESK_FADE_SETUPS` is on, which is the
default. The risk guard caps plan leverage at the pair's Hyperliquid exchange
maximum before sizing (and rejects the plan if that cap cannot be resolved).

Risk envelope (defaults in `desk/risk.py`): max 5x leverage (each plan is also
capped at the pair's exchange maximum), max 10% of equity as total margin, max
4 open positions (max 2 per side), max 2.5% risk per trade, max 8R open and 4R
per side as residual portfolio risk, plus a 3% daily-loss lock.

---

## 2. Prerequisites

| Tool | Version | Check |
|------|---------|-------|
| Windows 11 + PowerShell 7 | any recent | `pwsh --version` |
| Python | 3.12+ | `py -3.12 --version` |
| Git + GitHub Desktop | current | `git --version` |
| OpenCode | current | `opencode --version` |

macOS/Linux equivalents work for everything except the Windows scheduled-task
scripts (`*.ps1` installers), which are optional.

OpenCode must be authenticated with a provider that offers the free models the
desk agents use (see section 6). Run `opencode auth login` if needed.

---

## 3. Clone Freqtrade

With GitHub Desktop: **File -> Clone repository -> URL** tab, paste
`https://github.com/freqtrade/freqtrade.git`, choose
`Documents\GitHub\freqtrade` as the local path.

Or in a terminal:

```powershell
Set-Location $HOME\Documents\GitHub
git clone https://github.com/freqtrade/freqtrade.git
Set-Location freqtrade
git checkout master
```

Verify: `git log -1 --oneline` shows a recent commit, and
`Get-ChildItem` shows `freqtrade\`, `setup.py`, `requirements.txt`, etc.

---

## 4. Bring in the desk files

The operator will give you an archive (zip) or a file list containing the desk
additions. Copy them over the clone, preserving paths. Afterwards these must
exist:

| Path | What it is |
|------|------------|
| `desk/` | The brain package (config, risk, exchange_limits, journal, ft_api, market, news, screen, agent_runner, orchestrator, backtest, report, schedule, watchlist, state, agent_health, archive_watch) |
| `user_data/strategies/DeskStrategy.py` | Inert signal layer: no entries/exits of its own, 5x cap (and pair exchange max), -10% guard stop, R-based management (time stops, ATR trail, 1R scale-out), per-trade stop from the entry tag; `desk_signal_flip` skipped for faded `fd=1` trades and needs a completed post-entry 5m candle |
| `.opencode/agents/desk-scout.md` | Agent definitions (6 files) |
| `.opencode/agents/desk-technician.md` | |
| `.opencode/agents/desk-backtester.md` | |
| `.opencode/agents/desk-sentiment.md` | |
| `.opencode/agents/desk-committee.md` | |
| `.opencode/agents/desk-executor.md` | |
| `.opencode/commands/desk-trades.md` | `/desk-trades` slash command (closed-trade review) |
| `.opencode/skills/desk-trade-analysis/SKILL.md` | Report-only trade-review skill the command loads |
| `scripts/hl_1m_archive.py` (+ `.ps1`, installer) | 1-minute Hyperliquid candle archive. Drops the forming minute, merges the manifest per coin, and locks so two refreshes cannot overlap |
| `desk/archive_watch.py`, `scripts/run_desk_archive_watch.ps1`, `scripts/install_desk_archive_watch_task.ps1` | After a desk trade closes, refresh that coin, then again 30 minutes later (optional scheduled task `Desk_Archive_Watch`) |
| `scripts/run_desk_cycle.ps1`, `run_desk_schedule.ps1`, `install_desk_cycle_task.ps1` | Scheduled-cycle helpers (optional) |
| `dashboard.py`, `requirements-desk.txt` | Streamlit dashboard |
| `.streamlit/config.toml` | Dashboard theme: 20px base font, dark pinned |
| `watchlist.json` | 42 Hyperliquid perps |
| `FT-OPERATIONS.md`, `STARTUP.md`, `AGENTS.md`, `CHANGELOG.md` | Docs and project rules |

**Do NOT copy from the old machine:** `venv/`, `user_data/data/`,
`user_data/backtest_results/`, `user_data/config.json`, `env/.env`,
`user_data/desk/journal.jsonl`, any `.sqlite` file, any log. The operator will
create these fresh.

If the clone already has an `AGENTS.md` from upstream, keep both contents - the
desk section is additive.

Verify: `git status --short` shows the new files as untracked; that is fine.

---

## 5. Python environment

```powershell
Set-Location $HOME\Documents\GitHub\freqtrade
py -3.12 -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned   # only if activation is blocked
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
pip install -r requirements-dev.txt
pip install -r requirements-desk.txt
```

- `pip install -e .` installs Freqtrade (and its dependencies, including
  TA-Lib; if TA-Lib fails on Windows, install the official TA-Lib wheel first).
- `requirements-dev.txt` brings pytest.
- `requirements-desk.txt` brings Streamlit and streamlit-autorefresh.

Verify - the desk test suite must pass:

```powershell
.\venv\Scripts\python.exe -m pytest tests\desk -q
```

Expected: `248 passed` (a warning is normal). If any fail, stop and report the
failing test before continuing.

Also check: `.\venv\Scripts\freqtrade.exe --version`.

---

## 6. OpenCode agents

The six desk agents live in `.opencode/agents/` and are picked up
automatically when OpenCode runs from the repo root (OpenCode reads the
project `AGENTS.md` too - that is what gives the agent the project rules).

Each agent's model is the `model:` line in its file, and the ordered fallbacks
live in `desk/agent_models.json`. Whole-roster profiles are one command:

```powershell
.\venv\Scripts\python.exe -m desk agent-check --openfree     # free OpenCode pool
.\venv\Scripts\python.exe -m desk agent-check --nvidia      # NVIDIA NIM free tier
.\venv\Scripts\python.exe -m desk agent-check --google      # Google free tier
.\venv\Scripts\python.exe -m desk agent-check --subscribed  # Grok Build subscription
.\venv\Scripts\python.exe -m desk agent-check --mixmodel    # first roster preference
# add --apply to write; without it, it only reports
```

Example assignment with the free OpenCode pool (what a fresh install can use):

| Agent | Model |
|-------|-------|
| `desk-scout` | `opencode/nemotron-3.5-lightning-free` |
| `desk-technician` | `opencode/muse-ember-1.1-free#max` |
| `desk-backtester` | `opencode/deepseek-v4.1-flash-free#high` |
| `desk-sentiment` | `opencode/muse-ember-1.1-free#max` |
| `desk-committee` | `opencode/deepseek-v4.1-flash-free#high` |
| `desk-executor` | `opencode/nemotron-3.5-lightning-free` |

If one is not available in her account, pick the closest free model, edit that
agent's `model:` line, and update the roster table in `FT-OPERATIONS.md`
(section 4) to match.

Verify: `opencode models` lists the chosen models, and

```powershell
opencode run --agent desk-scout --auto "Reply with the single word: ready"
```

returns `ready`. (`--auto` approves non-denied permissions, which the desk
orchestrator already passes.)

The desk launches agents itself through `desk/agent_runner.py`. If `opencode`
is not on PATH, set `DESK_OPENCODE_BIN` to the executable path.

Optional `DESK_*` environment overrides (defaults work on a standard install):

| Variable | Meaning |
|----------|---------|
| `DESK_FT_API_URL` | Bot REST base URL (default `http://127.0.0.1:8080`) |
| `DESK_FT_API_USER` / `DESK_FT_API_PASSWORD` | REST credentials (otherwise read from the config) |
| `DESK_JOURNAL_PATH` | Decision journal location |
| `DESK_OPENCODE_BIN` | OpenCode executable if not on PATH |
| `DESK_AGENT_TIMEOUT_SEC` | Per-agent timeout (default 600) |
| `DESK_MAX_LEVERAGE` / `DESK_MAX_EQUITY_FRACTION` / `DESK_MAX_POSITIONS` / `DESK_MAX_RISK_PER_TRADE` | Risk envelope overrides |
| `DESK_FADE_SETUPS` | 0 trades the technician's own side instead of the faded side |
| `DESK_AGENT_ATTEMPT_TIMEOUT_SEC` / `DESK_AGENT_MAX_ATTEMPTS` | Per-attempt cap (default 360) and max models tried per stage (6) |
| `DESK_MAX_DAILY_LOSS` | Daily-loss lock as a fraction of equity (default 0.03) |
| `DESK_MAX_OPEN_R` / `DESK_MAX_CORRELATED_R` | Residual-R portfolio caps (default 8 / 4) |
| `DESK_LOSS_COOLDOWN_MINUTES` | No re-entry on a pair+side after a losing close (default 60) |
| `DESK_MIN_BACKTEST_TRADES` | Committee sample bar (default 30) |
| `DESK_MAX_SNAPSHOT_AGE_MIN` | Max 1m snapshot age since the last closed bar for a review or pre-execute check before refresh/reject (default 2) |
| `DESK_MAX_ENTRY_ZONE_DRIFT` | Max fraction the mark may sit outside the planned entry zone (default 0.005) |
| `DESK_SUBMIT_ORDERS` | Force allowing/blocking order submission |
| `DESK_ARCHIVE_HORIZON_MINUTES` | Second 1m refresh after a desk close (default 30) |
| `DESK_ARCHIVE_SETTLE_SEC` | Wait past the close so the exit minute is final (default 75) |

---

## 7. Bot config for paper trading (no exchange key)

Create `user_data/config.json` (gitignored - never commit it). Start from the
repo's `config_example.json` if present, then apply these values:

```json
{
  "max_open_trades": 4,
  "stake_currency": "USDC",
  "stake_amount": "unlimited",
  "tradable_balance_ratio": 0.1,
  "dry_run": true,
  "dry_run_wallet": 10000,
  "trading_mode": "futures",
  "margin_mode": "isolated",
  "exchange": {
    "name": "hyperliquid",
    "key": "",
    "secret": "",
    "pair_whitelist": ["BTC/USDC:USDC", "ETH/USDC:USDC", "SOL/USDC:USDC"]
  },
  "api_server": {
    "enabled": true,
    "listen_ip_address": "127.0.0.1",
    "listen_port": 8080,
    "username": "<pick one>",
    "password": "<pick one>",
    "jwt_secret_key": "<random string>",
    "ws_token": "<random string>",
    "CORS_origins": []
  },
  "force_entry_enable": true,
  "bot_name": "desk-bot",
  "initial_state": "running"
}
```

Notes:

- **No key is needed for paper trading.** Hyperliquid market data (candles,
  prices) is public, and dry-run orders are simulated locally. Leave `key` and
  `secret` empty. Never ask for her private key.
- The bot config's `max_open_trades`, `tradable_balance_ratio` and wallet are
  what make the paper account match the risk envelope (4 slots, 10% of equity
  as margin).
- `force_entry_enable: true` lets the desk's executor force entries over REST.
  The bot must be restarted after changing it.
- Validate before starting: `.\venv\Scripts\freqtrade.exe show-config -c user_data\config.json`
  and `.\venv\Scripts\freqtrade.exe test-pairlist -c user_data\config.json`.

If the exchange object demands credentials even in dry-run, do not improvise
keys - report it and ask the operator. Public OHLCV access should not need any.

---

## 8. Seed market data (public API)

The desk's screening and backtesting read a 1-minute archive at
`user_data/data/archive/hyperliquid/1m/{COIN}.parquet`. Seed it from public
Hyperliquid data:

```powershell
.\venv\Scripts\python.exe scripts\hl_1m_archive.py --coins BTC ETH SOL
```

Expected: one `OK <COIN> rows=... added=...` line per coin, then a `done` line.
Hyperliquid only serves the latest ~5000 one-minute bars, so the archive grows
from now forward. `--self-test` checks the script without network access.

Optional daily refresh task (needs an elevated shell):
`scripts\install_hl_1m_archive_task.ps1`.

Optional close watcher, after the bot is running:
`.\venv\Scripts\python.exe -m desk archive-watch --once` refreshes a coin when
a desk trade closes and again 30 minutes later.
`scripts\install_desk_archive_watch_task.ps1` registers that pass every minute.
On the original BOT-HOUSE it is already installed as SYSTEM (`Desk_Archive_Watch`).

Note: `freqtrade download-data` refuses Hyperliquid history ("does not support
downloading trades or ohlcv data"). The archive script and the desk's own
fetchers are the supported path.

---

## 9. Start the paper bot

In its own terminal (keep it open to watch the log):

```powershell
.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy
```

Verify from another terminal:

```powershell
.\venv\Scripts\python.exe -m desk ping      # {"status": "pong"}
```

The bot should also answer `http://127.0.0.1:8080/api/v1/ping`.

---

## 10. Verify the desk end to end

Run these in order, from the repo root, with the bot running:

```powershell
# 1. Scout one pair (uses the deterministic screen + the scout agent)
.\venv\Scripts\python.exe -m desk scan --pairs BTC/USDC:USDC

# 2. Full decision pipeline on a pair (technician, backtest, sentiment, committee)
.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long

# 3. Plain-English brief of the latest cycle
.\venv\Scripts\python.exe -m desk report

# 4. Upcoming market-anchored scan windows (Pacific time)
.\venv\Scripts\python.exe -m desk schedule --list

# 5. One full paper cycle without submitting anything
.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh

# 6. Paper order, only after a committee agreement or to test the plumbing
.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --dry-run
```

Expect: `scan` returns candidates with a thesis and invalidation; `review`
ends with a committee verdict (veto is a normal outcome - the committee vetoes
when the backtest sample is thin or expectancy is negative); `cycle` writes a
journal entry per stage. The journal rotates completed Pacific days into
`user_data/desk/archive/` once the active file passes 2,500 lines, and a
rules-version change can archive older rows immediately
(`python -m desk journal rotate --dry-run`). Recent `journal` and `report`
reads already span those archives; add `--include-archive` for the full
history. A row with no `rules_version` is v1; v2 rows are the 2026-12-23
18:58:57 PST BE-lock restart through 2026-12-25, v3 rows are the 2026-12-25
through 2026-12-27 fade skip, full-candle signal flip delay and exchange
leverage cap, v4 rows are the 2026-12-27 backtest PF/Sharpe + Monte Carlo/
walk-forward gate, paginated funding history and scout JSON repair, v5 rows
are the 2026-12-27 review-time deterministic entry guard (fresh 1m snapshot
or reject, mark inside/near the entry zone, mark + snapshot age in the
committee prompt and `trade_context`), v6 rows are the 2026-12-28 pre-execute
entry guard (fresh 1m snapshot, zone drift and first-target R rechecked
immediately before `forceenter`), v7 rows are the 2026-12-29 BE-lock
slippage cushion widened from 0.05% to 0.15% after HYPE #60, v8 rows are the
2026-12-30 funding-aware BE lock after SUPER #65 (accrued funding cost per
unit added to the 0.5R lock, tightening on each update as funding builds and
capped at 0.5R past entry; every stop_events row records `funding_fees`; the
Epoch 001 v8 card reset the count), v9 rows are the 2026-12-30 freshness
guard fix after UNI #68 (1m snapshot age measured from the last closed bar,
max age default lowered from 10 to 2 minutes, one per-coin refresh before
technician/execute, `trade_context` records the live mark next to fill
`open_rate`; the Epoch 001 v9 card reset the count), and new rows are v10
(2027-01-01 technician/backtester contract fix: technician `targets[0]` must
pay >= 1R from the entry-zone midpoint and the prompt forbids repo/code tools;
backtester replies must carry the full 25-key output shape with matching
pair/side or fail closed as `stage=backtest` status `error` with a
`backtester`-stage veto; the Epoch 001 v10 card reset the count).

---

## 11. Dashboard

```powershell
.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8510
```

Open `http://localhost:8510`. Tabs: Open trades, Closed trades, Desk journal,
Agents. It reads the bot REST API plus the recent tail of
`user_data/desk/journal.jsonl` (and `user_data/desk/archive/` when that tail
is shorter than 500 rows) and
refreshes every 30 seconds. The Open trades table keeps a fixed column order
(pair through fee status, then profit USDC and profit %, then R/stop columns
through opened) and sorts by `profit USDC` descending by default. Fonts and
colors come from `.streamlit/config.toml` (20px base font, dark theme pinned).

---

## 12. Optional: scheduled cycles

Only after the manual cycle works. `scripts\install_desk_cycle_task.ps1`
registers `Desk_Cycle` to run every 15 minutes, gated to the market-anchored
windows. It needs an elevated PowerShell. Run it under **her user account**,
not SYSTEM, if the sentiment agent should be able to reach her browser.

A cycle holds `user_data\desk\cycle.lock` for its whole run, so a second
cycle (scheduled or manual) started meanwhile exits immediately with a
`skipped` journal entry instead of doubling Hyperliquid traffic (a lock older
than 90 minutes is treated as a crashed run and replaced).

Sentiment note: the desk fetches RSS headlines itself and hands them to the
sentiment agent; the agent reaches X/news through browser tools only as a
fallback when a browser MCP is configured. Without one it scores what it was
given. That is fine for paper trading - do not block setup on it.

---

## 13. Never do these

- Enable live trading, add a private key, or connect a funded wallet without
  an explicit written instruction from the operator.
- Commit `user_data/config.json`, `env/.env`, the journal, trade databases or
  downloaded data.
- Let the bot hold more than 4 positions or more than 5x leverage.
- Install the scheduled task with `--submit` before the committee has produced
  sensible output on manual runs.
- Expose port 8080 or 8510 to the internet.

---

## 14. Troubleshooting

| Symptom | Likely fix |
|---------|-----------|
| `pytest` fails at import | Run from the repo root with the venv Python; check `pip install -e .` finished |
| TA-Lib install error | Install the official TA-Lib wheel for her Python, then `pip install -e .` again |
| Bot won't start: config validation | Compare with `config_example.json`; `freqtrade show-config -c user_data/config.json` prints the merged config |
| `desk ping` connection refused | Bot not running, or API server disabled/port busy |
| Agent call fails: model not found | The `model:` in that agent file is not enabled in her account - swap it and update the roster table |
| Agent prompt truncated to one line | On Windows, opencode is a `.cmd` shim; `desk/agent_runner.py` resolves it to the real CLI - do not revert that |
| `desk scan` skips everything | The 1m archive is missing/stale - run `scripts\hl_1m_archive.py` (section 8) |
| Sentiment always neutral | No browser MCP / web search available - expected |
| Committee always vetoes | Expected with a small archive; it needs >= 30 backtest trades |
| Two `python.exe` in Task Manager | Normal on Windows: the venv launcher plus its child worker is ONE process tree |
| Backtest fails: `429 Too Many Requests` on `api.hyperliquid.xyz/info` | Hyperliquid rate limit shared per IP - the desk retries twice with backoff and the cycle lock stops overlapping cycles; if it persists, wait a minute and rerun |

---

## 15. Definition of done

- [ ] `pytest tests\desk -q` -> 272 passed
- [ ] `freqtrade --version` works, `DeskStrategy` loads
      (`freqtrade list-strategies -c user_data\config.json`)
- [ ] Bot runs in dry-run, `desk ping` -> pong
- [ ] `desk scan` returns at least one candidate with thesis + invalidation
- [ ] `desk review` completes and the committee returns a verdict
- [ ] `desk cycle --watchlist --refresh` writes journal entries
- [ ] Dashboard answers on `http://localhost:8510`
- [ ] `opencode run --agent desk-scout --auto "..."` answers
- [ ] No secret, key or config file is staged in git

Report the checklist results back to the operator with any deviations.
