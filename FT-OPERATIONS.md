# FT-OPERATIONS - running the AI perps desk

Every command a user or scheduled task can run against this project. Keep this
file current whenever a command, switch, port or schedule changes (see
`AGENTS.md`).

All commands run from the repository root in PowerShell 7:

```powershell
Set-Location C:\Users\c_sia\Documents\GitHub\freqtrade
```

## 1. Environment

```powershell
# Activate the venv (optional; direct .\venv\Scripts\... paths also work)
.\venv\Scripts\Activate.ps1

# Versions
.\venv\Scripts\freqtrade.exe --version
.\venv\Scripts\python.exe --version
```

Python 3.12.10, Freqtrade 2026.11-dev-a6456ff8d.

## 2. Start the trading bot

```powershell
.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy
```

`user_data\config.json` already sets dry-run, Hyperliquid futures, isolated
margin, USDC stake, max 4 trades and the 10% tradable balance ratio.

### `trade` switches available in this version

| Switch | Meaning |
|--------|---------|
| `-c PATH, --config PATH` | Config file. Repeatable. `-` reads stdin |
| `-s NAME, --strategy NAME` | Strategy class name |
| `--strategy-path PATH` | Extra strategy lookup path |
| `--recursive-strategy-search` | Search strategy subfolders recursively |
| `--userdir PATH` | User data directory |
| `-d PATH, --datadir PATH` | Historical data directory |
| `--db-url PATH` | Trade database URL (default dry-run: `sqlite:///tradesv3.dryrun.sqlite`) |
| `--dry-run` | Force dry-run and strip exchange secrets |
| `--dry-run-wallet AMOUNT` | Starting balance for dry-run/backtest |
| `--fee FLOAT` | Fee ratio, applied on entry and exit |
| `--logfile FILE` | Log destination (`syslog` and `journald` are special values) |
| `-v, --verbose` | More logging (`-vv`, `-vvv`) |
| `--no-color` | Disable colored output |
| `--sd-notify` | Notify systemd |

Start detached (background) example:

```powershell
Start-Process -FilePath ".\venv\Scripts\freqtrade.exe" `
  -ArgumentList "trade","-c","user_data\config.json","--strategy","DeskStrategy" `
  -WorkingDirectory (Get-Location)
```

Stop the bot with Ctrl+C in its terminal. If it was started detached, stop the
process listening on the REST port (this kills whatever owns port 8080):

```powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue |
  ForEach-Object { Stop-Process -Id $_.OwningProcess }
```

Files: log `user_data\logs\desk-bot.log`, dry-run DB
`tradesv3.dryrun.sqlite`, REST API `http://127.0.0.1:8080/api/v1`.

## 3. Bot status and REST API

```powershell
# API health
.\venv\Scripts\python.exe -m desk ping

# Balance and open trades from the running bot
.\venv\Scripts\python.exe -m desk status

# Recent desk decisions (last N already spans archives when the active file is short)
.\venv\Scripts\python.exe -m desk journal --limit 20
.\venv\Scripts\python.exe -m desk journal --include-archive --limit 0

# Journal archives, integrity and rotation
.\venv\Scripts\python.exe -m desk journal archives
.\venv\Scripts\python.exe -m desk journal check --include-archive
.\venv\Scripts\python.exe -m desk journal rotate --dry-run
.\venv\Scripts\python.exe -m desk journal rotate --reason rules --dry-run

# Plain-English brief
.\venv\Scripts\python.exe -m desk report
.\venv\Scripts\python.exe -m desk report --include-archive
.\venv\Scripts\python.exe -m desk report --file user_data\desk\last_review.json
.\venv\Scripts\python.exe -m desk report --pair BTC/USDC:USDC --side long
```

`report` with no arguments summarizes the latest cycle in the recent journal
(the last 200 rows, which already fall back into archives). `--include-archive`
searches the full archived history for that latest cycle.
With `--pair/--side` it runs the review first and saves the result to
`user_data\desk\last_review.json`.

Raw endpoint: `http://127.0.0.1:8080/api/v1/ping` returns `{"status":"pong"}`.
Credentials are in `user_data\config.json` (`api_server.username` / `password`).

## 4. Desk brain commands

```powershell
# Scan the whitelist with the scout agent
.\venv\Scripts\python.exe -m desk scan
.\venv\Scripts\python.exe -m desk scan --pairs BTC/USDC:USDC ETH/USDC:USDC

# Scan every pair in watchlist.json (42 Hyperliquid perps by default)
.\venv\Scripts\python.exe -m desk scan --watchlist

# Use another watchlist file (JSON or TXT)
.\venv\Scripts\python.exe -m desk scan --watchlist --watchlist-file user_data\my_list.json

# One automated pass: refresh candles, scan, review, optionally submit
.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh
.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh --submit
.\venv\Scripts\python.exe -m desk cycle --pairs BTC/USDC:USDC ETH/USDC:USDC --json

# Deterministic 60s trigger loop -> user_data\desk\hotlist.json
# (DISABLED by default; the next cycle reviews hotlist pairs first, fade off)
$env:DESK_TRIGGER_ENABLED = "1"
.\venv\Scripts\python.exe -m desk trigger --watchlist --once
.\venv\Scripts\python.exe -m desk trigger --watchlist

# Refresh the 1m archive when a desk trade closes, then again after 30 minutes
.\venv\Scripts\python.exe -m desk archive-watch --once
.\venv\Scripts\python.exe -m desk archive-watch
.\venv\Scripts\python.exe -m desk archive-watch --once --horizon 30 --settle 75

# Market-anchored schedule (Pacific time, DST handled)
.\venv\Scripts\python.exe -m desk schedule --list
.\venv\Scripts\python.exe -m desk schedule --check
.\venv\Scripts\python.exe -m desk schedule --run --refresh

# Agent health: probe each desk agent's model, swap offline ones
.\venv\Scripts\python.exe -m desk agent-check
.\venv\Scripts\python.exe -m desk agent-check --apply
.\venv\Scripts\python.exe -m desk agent-check --json
.\venv\Scripts\python.exe -m desk agent-check --subscribed --apply
.\venv\Scripts\python.exe -m desk agent-check --openfree --apply
.\venv\Scripts\python.exe -m desk agent-check --nvidia --apply
.\venv\Scripts\python.exe -m desk agent-check --google --apply
.\venv\Scripts\python.exe -m desk agent-check --mixmodel --apply

# Deterministic backtest of a setup: converts the 1m archive to Freqtrade
# data, generates a strategy, runs backtesting with fees and funding.
.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.02 --entry-low 47550 --entry-high 47750 --target 48264
.\venv\Scripts\python.exe -m desk backtest --setup user_data\desk\setup.json
# Pool the setup geometry across 6 watchlist pairs for a usable sample
.\venv\Scripts\python.exe -m desk backtest --setup user_data\desk\setup.json --basket 6

# Full review: snapshot freshness -> technician -> book pre-check -> entry-zone
# guard -> backtester -> sentiment -> committee -> pre-execute live guard -> execute
# (drops before the technician when that pair is already open, so a second
# order cannot be merged into the live trade; drops when the 1m snapshot is
# stale/missing after one per-pair refresh, when the entry zone is invalid, or
# when the mark is outside the planned zone by more than the drift allowance;
# drops right after the technician when that side's position slots are full,
#  the stop is under 0.25 of the 1h ATR, or the first target pays under 1R in
#  the traded direction (a target on the wrong side of the entry counts too), and
#  right after the backtest when it has fewer than 30 trades, profit factor is
#  below 1, Sharpe is not positive, walk-forward is fragile, Monte Carlo
#  P(profit) is below 60%, or the backtester reply breaks the 25-key output
#  contract (missing fields, wrong pair/side or nested shape; fail-closed error))
.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long
.\venv\Scripts\python.exe -m desk review --pair ETH/USDC:USDC --side short

# Submit an approved plan (risk guard sizes it, then calls the REST API)
.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --dry-run
.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5

# Optional explicit margin cap (the guard only shrinks, never grows)
.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --margin 100
```

`submit` flags: `--pair`, `--side long|short`, `--stop` (fraction of price),
`--leverage` (default 5), `--margin`, `--dry-run`. Before sizing, the risk
guard caps the plan leverage at the pair's Hyperliquid exchange maximum
(`meta` `maxLeverage`; e.g. SUPER is 3x while BTC is 40x), so margin and
risk use the capped leverage and the journal risk row records
`requested_leverage` and `exchange_max_leverage`. If that maximum cannot be
resolved (API down, no cached cap), the plan is rejected instead of falling
back to 5x. Immediately before `forceenter`, `execute()` re-reads a fresh 1m
snapshot (one per-pair refresh if stale/missing) and, for a cycle setup,
rechecks the entry zone and first-target R against the live mark. A stale
snapshot, invalid zone, mark outside the zone by more than
`DESK_MAX_ENTRY_ZONE_DRIFT`, or first target under 1R blocks the order and
writes a `risk/blocked` row with `guard_status`, `check: before_execute`, and
the live mark/age.

The decision journal stays at `user_data\desk\journal.jsonl`. When it passes
2,500 lines, the next completed cycle archives every finished prior Pacific
day into `user_data\desk\archive\` as
`journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl` (one rules version per file,
monotonic sequence). The current Pacific day stays active. A rules-version
change (`--reason rules`) also archives older-version rows, including rows
from today. Rotation refuses a live `cycle.lock`, never splits a JSONL line
or a cycle, verifies line counts and SHA-256, and keeps a one-time
`journal.pre-rotation.bak` in the archive directory. New rows record
`rules_version` (current generation is v10, the 2027-01-01 technician/
backtester contract fix: the technician prompt requires `targets[0]` to pay
at least 1R from the entry-zone midpoint and forbids repo/code tools, and the
backtester reply must carry the full 25-key output shape with matching
pair/side or fail closed as a `backtest` status `error` with a `backtester`
stage veto; v9 was the 2026-12-30 freshness guard
fix after UNI #68: 1m snapshot age is measured from the last closed bar
(`open_time + 1 minute`), `DESK_MAX_SNAPSHOT_AGE_MIN` default lowered from 10
to 2 minutes with one per-coin refresh before technician/execute when stale,
and `trade_context` records the live pre-execute mark next to the fill
`open_rate`; v8 was the 2026-12-30 funding-aware BE lock after SUPER #65: the
0.5R lock adds accrued funding cost per unit (`-funding_fees / amount` when
funding is a cost; rebates ignored) to the round-trip fees 0.09% + 0.15%
cushion, tightening on each update while capped at 0.5R past entry, and each
stop_events row records `funding_fees`; v7
was the 2026-12-29 BE-lock slippage cushion widened from 0.05% to 0.15% after
HYPE #60; v6 was the 2026-12-28 pre-execute entry
guard: fresh 1m snapshot, zone drift and first-target R rechecked immediately
before `forceenter`; v5 was the 2026-12-27 deterministic review-time entry
guard: fresh 1m snapshot or reject, mark within/near the planned entry zone,
and mark + snapshot age in the committee prompt and `trade_context`; v4 was
the 2026-12-27 backtest PF/Sharpe + Monte Carlo/walk-forward gate, paginated
funding history and deterministic scout JSON repair; v3 was the 2026-12-25
fade skip + full-candle signal flip delay and per-pair exchange maximum
leverage cap; v2 started at the 2026-12-23 18:58:57 PST BE-lock restart); a
row with no version counts as v1. `journal rotate --dry-run`
prints the plan without writing. `journal check --include-archive` validates
the active file plus archive sequence and date continuity. The active epoch
card is `user_data\desk\epochs\epoch-001.md` (Epoch 001 v10, opened 2027-01-01
PST with the count reset after the technician/backtester contract fix); superseded
cards are archived under `user_data\desk\epochs\archive\`.

Entry guard (`desk/orchestrator.py`, defaults in `desk/config.py`): before the
technician and again after the technician/fade/slot checks, the review reads
the pair's 1m snapshot. A missing/error snapshot, missing `age_min`, or
`archive_age_min` above `DESK_MAX_SNAPSHOT_AGE_MIN` (default 2 minutes since
the last closed 1m bar) is first retried with one per-pair
`hl_1m_archive.py` refresh; if it is still
unusable the review is dropped at `pre_entry` and journaled as
`skipped/stale_snapshot` (check `before_technician` or `after_technician`
with the age and mark). After the technician, `entry_zone` must be a valid
two-value positive range; otherwise the review is dropped as
`skipped/entry_zone_invalid`. The current mark (snapshot `last`) must sit
inside the zone or within `DESK_MAX_ENTRY_ZONE_DRIFT` (default 0.005 = 0.5%)
of the nearest zone edge; a larger gap drops the review as
`skipped/mark_outside_entry_zone` with mark, zone, drift and snapshot age in
the payload. The post-technician guard also drops a setup whose stop is under
0.25 of the 1h ATR (`skipped/stop_too_tight`) or whose first target pays under
1R from the zone midpoint in the traded direction
(`skipped/target_too_close`); the technician prompt tells the model to put
`targets[0]` at >= 1R from the midpoint (fade mirrors only `targets[0]`, so
the distance is unchanged), reject with `valid: false` when no 1R target is
realistic, and never inspect the repository or run code (no glob, grep, read,
shell or execute). Passing setups carry `market` (`mark`, `archive_age_min`,
`entry_zone`, `zone_drift`) into the committee prompt's `Market check:` line,
the committee journal payload, and `trade_context` (top-level fields and the
review result). `cycle/start` records both guard knobs. The execute row keeps
the live `market` beside the fill `result`, and `trade_context` records the
live pre-execute `mark` next to the fill `open_rate` (v9+).

Immediately before `forceenter` (after the risk guard, cooldown, already-open
and submission checks), `execute()` runs the same check against a fresh 1m
snapshot for the coin about to trade: stale/missing is refreshed once and then
blocks as `stale_snapshot`; a cycle also passes the setup's `entry_zone` and
`targets`, so the live mark must stay within `DESK_MAX_ENTRY_ZONE_DRIFT` of the
zone and the first target must still pay at least 1R from that mark. A block
writes `risk/blocked` with `guard_status` (`stale_snapshot`,
`entry_zone_invalid`, `mark_outside_entry_zone` or `target_too_close`),
`check: before_execute`, and live market fields, and the Desk journal card
shows `Execution: BLOCKED - <reason>`. A passing execution records the live
`market` beside the fill result, and `trade_context` prefers it over the older
review snapshot and includes the fill `open_rate`. This closes the gap where a
long multi-coin cycle lets the reviewed snapshot age or price leave the zone
before committee returns (STRK #58), and the older-snapshot gap closed by the
2-minute bar-close age limit (UNI #68). Only coins actually
about to execute run this check, so its cost does not grow with cycle length.

`cycle` flags: `--pairs`, `--watchlist`, `--watchlist-file`, `--refresh`
(pull fresh candles first), `--submit` (send agreed setups through the risk
guard), `--max-candidates` (default 6), `--json`. Without `--submit` it only
proposes. `--submit` needs `force_entry_enable: true` in the bot config (it is
set now; restart the bot after changing it). Each agreed setup also passes the
pre-execute entry guard immediately before `forceenter` (fresh 1m snapshot,
zone drift, target R). A cycle holds
`user_data\desk\cycle.lock` for its whole run: a second `desk cycle` started
meanwhile exits at once with a `skipped` journal entry (a lock older than 90
minutes counts as a crashed run and is replaced). The lock records the
holder's pid, start time and source, and `cycle/start` records the same
`source` - `scheduled` when started by `run_desk_schedule.ps1` or
`run_desk_cycle.ps1`, `manual` for a hand-run `desk cycle` - so a skipped
entry names the run that held it. Each `cycle/start` also records the matched
`window` label, so runs are attributable. When `user_data\desk\hotlist.json`
has entries, `scan` puts those pairs first and the cycle journals a
`hotlist/consumed` entry; their reviews run with the fade off (the trigger
already picked the side) and the entry tag records `fd=0`. Faded entries carry
`fd=1` in the tag. `desk_signal_flip` is skipped for `fd=1` trades, and for
any trade it fires only after a completed 5m candle that opened at or after
entry (so the pre-entry candle cannot close a fresh trade). The strategy only
reloads when the freqtrade bot restarts; each cycle is a new process.

`schedule` flags: `--list` (upcoming windows in Pacific), `--check` (exit 0
inside a window), `--run` (run a cycle inside a window - waits out a cycle
that still holds the lock and retries while the window stays open),
`--hourly` (also treat the hourly candle close at :01 as a window - the
"more runs per day" experiment; it matches only AFTER the close and a tick
that lands a few minutes early waits for it; `run_desk_schedule.ps1` passes
it),
`--days`, `--submit`,
`--refresh`, `--ensure-agents` (probe agent models and swap offline ones
before the cycle; `scripts\run_desk_schedule.ps1` already passes it, so every
scheduled window self-heals first).

`backtest` flags: `--setup` (technician JSON file) or `--pair`, `--side`,
`--stop`, `--entry-low`, `--entry-high`, `--target`; plus `--timeframe`
(default `auto`: 5m when the archive spans 30+ days, 15m at 7+ days, else 1h),
`--basket` (default 6: the setup pair plus the most liquid watchlist pairs,
each re-anchored to the setup's zone/target geometry; 1 = setup pair only),
`--target-r N` (experimental: exit at N x the stop distance from the zone
mid), `--fade` (experimental: invert the side and mirror the target),
`--fee` (default 0.00045), `--wallet` (default 10000), `--timerange`,
`--funding-rate` (constant hourly override).
- The basket runs every pair in ONE freqtrade invocation, so trades,
  walk-forward and Monte Carlo use the pooled sample (a 6-pair COMP setup gave
  122 trades instead of 1). `trades_per_pair` in the result shows where they
  came from; the setup pair keeps its exact levels and the siblings only
  borrow the relative geometry.
- Reads the 1m archive, writes Freqtrade data under
  `user_data\data\hyperliquid\futures\`, generates a strategy under
  `user_data\strategies\desk\`, and stores results under
  `user_data\backtest_results\desk\`.
- When the 1m archive is short, it also fetches the latest 5000 candles of the
  requested timeframe directly from Hyperliquid (1h is about 208 days), so a
  recently listed coin still gets a meaningful sample. Archive candles win on
  overlap; if the API fails it falls back to the archive only.
- Funding comes from Hyperliquid hourly funding history, paginated across the
  API's 500-row cap, with millisecond timestamps floored to the hour before
  reindexing and a constant fallback (0.0000125/hour) when the API is
  unavailable.
- A Hyperliquid 429 during the freqtrade run is retried twice with 30s/90s
  backoff (`desk/backtest.py`); any other failure raises immediately and
  `desk backtest` prints a JSON error object instead of a traceback.
- Each result also carries `walk_forward` (trades split into 4 chronological
  windows: consistency, average expectancy, verdict stable/mixed/fragile) and
  `monte_carlo` (2000 seeded bootstrap resamples: P(profit), P(ruin), return
  and drawdown percentiles). The orchestrator drops a setup before sentiment
  and committee when profit factor is below 1, Sharpe is not positive, the
  fields are missing, walk-forward is fragile, or Monte Carlo P(profit) is
  below 60%. The backtester agent prompt carries the full 25-key output shape
  (`pair`, `side`, `timeframe`, `strategy`, `profit_total`,
  `profit_total_abs`, `history`, `bars`, `primary_share` and all nested
  `basket`/`trades_per_pair`/`primary`/`walk_forward`/`monte_carlo` fields)
  and requires copying the command's JSON verbatim. Before the low-sample and
  metric gates, `Orchestrator.backtest_contract_problem` validates the reply:
  all 25 typical keys (on a zero-trade run the per-pair fields may be
  omitted), `pair`/`side` must match the requested setup, and nested shapes
  must match their types. A trimmed or mismatched reply fails closed as a
  journal `backtest` status `error` and a veto at the `backtester` stage, so
  missing metadata never reaches committee or `trade_context`. The committee
  prompt carries the same metric floor.

Watchlist (`watchlist.json` in the repo root):
- JSON list, or an object with `coins`, `pairs` or `watchlist`.
- Entries are tickers (`ETH`) or full pairs (`ETH/USDC:USDC`); tickers expand
  to `<COIN>/USDC:USDC`.
- `--watchlist-file` also accepts a TXT file, one entry per line, `#` comments.
- Pairs with no archived candles appear under `skipped`; seed them with
  `scripts\hl_1m_archive.py`.
- Candidates are pre-screened deterministically (archive age <= 25h,
  |24h change| >= 1%, 24h range >= 1.5x ATR, volume > 0). The scout only writes
  thesis and invalidation for that fixed shortlist, so the set is stable across
  runs; `passed` lists rejected pairs with reasons.
- Each snapshot also carries a 1h regime label (trend_up / trend_down / range)
  computed from the full archive (EMA20 slope, price vs EMA50, ATR%). It is
  context for the scout and technician and does not change the chosen side.

Desk environment overrides (`DESK_` variables, all optional):
`DESK_FT_API_URL`, `DESK_FT_API_USER`, `DESK_FT_API_PASSWORD`,
`DESK_JOURNAL_PATH`, `DESK_OPENCODE_BIN`, `DESK_AGENT_TIMEOUT_SEC` (default 600),
`DESK_AGENT_ATTEMPT_TIMEOUT_SEC` (default 360), `DESK_AGENT_MAX_ATTEMPTS`
(default 6), `DESK_MAX_LEVERAGE`, `DESK_MAX_EQUITY_FRACTION`,
`DESK_MAX_POSITIONS`, `DESK_MAX_RISK_PER_TRADE`, `DESK_MIN_BACKTEST_TRADES`
(default 30), `DESK_SUBMIT_ORDERS`, `DESK_ARCHIVE_SESSIONS` (default off; the
scheduled runner sets it so its agent sessions stay out of the app's session
lists), `DESK_FADE_SETUPS` (default on: the technician's setup is mirrored -
same zone, inverted side and target - because its continuation reads have
been anti-predictive; set 0 to trade the technician's direction as-is),
`DESK_MAX_DAILY_LOSS` (default 0.03: entries lock for the UTC day when
equity drops that far below the day baseline), `DESK_MAX_OPEN_R` (default 8)
and `DESK_MAX_CORRELATED_R` (default 4) for the residual-R portfolio caps,
`DESK_LOSS_COOLDOWN_MINUTES` (default 60: no re-entry on the same pair+side
after a losing close), `DESK_MAX_SNAPSHOT_AGE_MIN` (default 2: max age in
minutes since the last closed 1m bar (`open_time + 1m`) of the snapshot used
for a review or pre-execute check before refreshing that pair once and
rejecting if still stale),
`DESK_MAX_ENTRY_ZONE_DRIFT` (default 0.005: max fraction the mark may sit
outside the planned entry zone before the review is dropped or the pre-execute
check blocks the order), `DESK_ARCHIVE_HORIZON_MINUTES` (default 30: second
1m-archive refresh after a desk close) and `DESK_ARCHIVE_SETTLE_SEC`
(default 75: wait past the close so the exit minute is final before that refresh).

Agent calls run with `--auto` (non-denied permissions approved) and fail closed:
a failed stage is journaled and the review returns a veto instead of crashing.
Analysis stages (scout, technician, backtest, sentiment, committee) retry on
the next model in `desk/agent_models.json` when an attempt times out or
errors: each attempt is capped by `DESK_AGENT_ATTEMPT_TIMEOUT_SEC`, up to
`DESK_AGENT_MAX_ATTEMPTS` models. The executor is never retried, so a timeout
can never double-submit an order. Agent JSON that is structurally malformed
in the common small-model ways (a missing comma between fields, a missing
closing brace before the next array object, or trailing commas) gets one
deterministic repair attempt before the stage fails closed.

Every agent call prints a `[desk] <stage> -> <agent> via <model> (attempt N)`
line to stderr and titles its session `desk <stage> <pair>`, so a manual run
shows progress and its sessions stay visible in the OpenCode sidebar unless
`DESK_ARCHIVE_SESSIONS` is on.

### Desk agent roster (model assignments)

Last verified 2026-12-30 (NVIDIA profile after NIM restored `nemotron-3.5-super-vl-120b-a12b`).

| Agent | Job | Model | Defined in |
|---|---|---|---|
| `desk-scout` | thesis + invalidation for each screened candidate | `nvidia/poolside/laguna-xs-2.1` | `.opencode/agents/desk-scout.md` |
| `desk-technician` | entry zone, stop, targets | `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` | `.opencode/agents/desk-technician.md` |
| `desk-backtester` | runs `desk backtest`, reports metrics | `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` | `.opencode/agents/desk-backtester.md` |
| `desk-sentiment` | news + social score (the desk pre-fetches RSS headlines; browser tools only as fallback) | `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `.opencode/agents/desk-sentiment.md` |
| `desk-committee` | agree or veto the setup | `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` | `.opencode/agents/desk-committee.md` |
| `desk-executor` | submits the approved plan once through the risk guard | `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` | `.opencode/agents/desk-executor.md` |

`desk/agent_models.json` holds the ordered model preferences. qwen4-35b-a3b
was removed on 2026-12-19 (about 180s per turn and one masked failure on
NIM). SubQ Savant 1.4 Free was retired on 2026-12-23; DeepSeek V4.1 Flash
1214 Free (`opencode/deepseek-v4.1-flash-free#high`) takes its `--openfree`
backtester/committee slots and every roster fallback. `--nvidia` and
`--subscribed` never used SubQ; `--mixmodel` restores each roster's first
preference, none of which was SubQ. The `--nvidia` profile assigns scout on
laguna, technician and committee on nemotron-3.5-super-vl-120b-a12b,
backtester on nemotron-3.5-lightning, and sentiment and executor on
nemotron-3-nano-omni. The `--google` profile assigns scout and backtester on
Gemini 3.1 Flash-Lite, and technician, sentiment, committee and executor on
Gemini 3.5 Flash-Lite (`#high`). Free-first lineup (`--mixmodel`): scout on
laguna, backtester on nemotron-3.5-lightning, technician, committee and
sentiment on Gemini 3.5 Flash-Lite, and executor on nemotron-3-nano-omni.
Google free-tier limits: Gemini 3.5 / 3.1 Flash-Lite 15 RPM, 250K TPM, 500
RPD each; Gemini Flash family 5 RPM, 250K TPM, 20 RPD; Gemma 4 26B 30 RPM,
16K TPM, 14,400 RPD. RPD resets at midnight Pacific and free-tier prompts are
used for training. The `--google` split keeps each Flash-Lite model around
45-51% of its 500 RPD (~225-257 requests/day including the per-cycle
`agent-check` probes); the 20 RPD Gemini Flash models cannot be primaries
because the ~30 scheduled probes per day exceed their daily cap, and Gemma
4 26B is too tight on TPM for the ~14K-token scout and sentiment prompts (and
showed long reasoning turns on technician/committee). Catalog-listed but
unusable from this install: glm-5.3-flash and step-5-preview (timeouts at
120s and 180s), gemma-4-31b-it, nemotron-3.5-bolt-e4b, kimi-k3.1-pro. The
OpenCode free pool (per-model daily caps, resets ~00:00 UTC) and metered
Cloudflare Workers AI are late fallbacks, and Grok Build (operator
subscription) is the final fallback on every roster.

When a model is retired or renamed in OpenCode, the agent call fails and the
review vetoes (fail-closed) - check `user_data\desk\journal.jsonl` for the
error. To replace it: pick an available model from the OpenCode model list,
edit the `model:` line in that agent's file, update this table, and re-run a
review to confirm. Suffixes (`#high`, `#max`) are reasoning variants; the model
must exist with that variant or the call fails.

`desk agent-check` automates that: it probes the model each agent is using
now, and only when that model is offline does it walk the ordered preferences
in `desk/agent_models.json` and (with `--apply`) point the agent at the first
online one. A working model is never replaced, so the check does not ping
models that are not in active use. It probes each model once per run with one
retry; the scheduled cycle runs it first, inside the window.

## 5. Hyperliquid candle archive

```powershell
# Run the archive now for the pair whitelist plus watchlist
.\venv\Scripts\python.exe scripts\hl_1m_archive.py

# Options
.\venv\Scripts\python.exe scripts\hl_1m_archive.py --dry-run
.\venv\Scripts\python.exe scripts\hl_1m_archive.py --self-test
.\venv\Scripts\python.exe scripts\hl_1m_archive.py --coins BTC,ETH
.\venv\Scripts\python.exe scripts\hl_1m_archive.py --coins SUPER --lock-wait 0

# Wrapper
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hl_1m_archive.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\hl_1m_archive.ps1 -DryRun
```

Data: `user_data\data\archive\hyperliquid\1m\{COIN}.parquet`, plus
`_manifest.json`, `_archive.log` and `_archive.lock`. Hyperliquid keeps only
~5000 bars, so the file grows forward one day at a time; a gap line is
permanent.

A run drops the still-forming minute, so the last stored bar is the last
closed minute. `--coins SUPER` merges SUPER into `_manifest.json` and leaves
the other coins in place. Writers take `_archive.lock` for the whole run
(parquet temp names are unique per process). `--lock-wait` defaults to 240
seconds; `0` exits 2 immediately when another refresh holds the lock and
writes nothing. `--dry-run` does not take the lock.

### Closed-trade archive watch (Desk_Archive_Watch)

`desk archive-watch` polls the bot's most recently closed trades. A trade
whose `enter_tag` starts with `desk:` gets two refreshes of that coin: one
after the close minute has settled (default 75 seconds), and one 30 minutes
after the close. A close whose horizon has already passed, and that is older
than the horizon plus 20 minutes, is marked seen and not refreshed. State is
`user_data\desk\archive_watch.json` (gitignored). A busy archive (exit 2)
leaves the job queued. A coin that keeps failing is dropped after 3 attempts.

```powershell
# One pass (also what the scheduled task runs)
.\venv\Scripts\python.exe -m desk archive-watch --once

# Stay running
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\run_desk_archive_watch.ps1

# Install: every 1 minute, current user, BOT-HOUSE only
powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1

# Run with no user logged on (elevated)
powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1 -RunAsSystem

# Remove
powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1 -Uninstall
```

Task management uses the same `schtasks /Query|Run|End|Delete /TN
"Desk_Archive_Watch"` commands as the archive task below. The task runs
`scripts\run_desk_archive_watch.ps1 -Once`. `MultipleInstances = IgnoreNew`,
so a slow refresh is not stacked. It does not start the bot and it does not
need a bot restart: it only reads the REST API.

Current install (BOT-HOUSE, 2026-12-25): every 1 minute, status Ready, runs as
SYSTEM (schtasks shows Logon Mode "Interactive/Background"), hidden. Last
result 0 at 10:47 local. It runs with no user logged on.

### Scheduled task (Desk_HL_1m_Archive)

```powershell
# Install (daily 04:20, current user, BOT-HOUSE only)
powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1

# Install with another time
powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1 -Time 04:20

# Remove
powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1 -Uninstall
```

Task management:

```powershell
schtasks /Query /TN "Desk_HL_1m_Archive" /V /FO LIST
schtasks /Run /TN "Desk_HL_1m_Archive"
schtasks /End /TN "Desk_HL_1m_Archive"
schtasks /Delete /TN "Desk_HL_1m_Archive" /F
```

### Run without a logged-on user (survives reboot)

Run these in an elevated PowerShell. `StartWhenAvailable` is already true, so
a run missed during a reboot executes when the machine comes back.

```powershell
# Recommended - run as SYSTEM: no password, runs with no user logged on,
# and has network access for the Hyperliquid API.
schtasks /Change /TN "Desk_HL_1m_Archive" /RU SYSTEM

# Alternative - run as your account with a stored password
# (schtasks prompts for the password; it is not written to history).
schtasks /Change /TN "Desk_HL_1m_Archive" /RU "$env:USERDOMAIN\$env:USERNAME" /RP *

# Verify: Logon Mode should no longer be "Interactive only".
schtasks /Query /TN "Desk_HL_1m_Archive" /V /FO LIST

# Revert to interactive-only by re-running the installer.
powershell -ExecutionPolicy Bypass -File scripts\install_hl_1m_archive_task.ps1
```

Current install: daily 04:20, status Ready, runs as SYSTEM (schtasks shows
Logon Mode "Interactive/Background"), so it runs with no user logged on.

### Desk cycle task (Desk_Cycle)

Runs every 15 minutes but starts a cycle only inside a scan window. Windows in
Pacific time:

| Window | PST | PDT |
|--------|-----|-----|
| US pre-open (1h before 09:30 ET) | Weekdays 05:30 | Weekdays 05:30 |
| US post-open (1h after US open) | Weekdays 07:30 | Weekdays 07:30 |
| Tokyo post-open (1h after 09:00 JST) | Sun-Thu 17:00 | Sun-Thu 18:00 |
| Tokyo Monday pre-open | Sunday 15:00 | Sunday 16:00 |

```powershell
# Install: check every 15 minutes, current user
powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1

# Run with no user logged on (elevated)
powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem

# Also submit setups the committee agrees on
powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem -Submit

# Options: -EveryMinutes 15 -TaskName Desk_Cycle
# Remove
powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -Uninstall
```

The task runs `scripts\run_desk_schedule.ps1`, which starts
`desk cycle --watchlist --refresh` only when `desk schedule --check` matches
(handled in code, DST included). `MultipleInstances = IgnoreNew` prevents
overlap. Task management uses the same `schtasks /Query|Run|End|Delete
/TN "Desk_Cycle"` commands as the archive task above.

## 6. Validate and research commands

```powershell
# Config and market checks
.\venv\Scripts\freqtrade.exe show-config -c user_data\config.json
.\venv\Scripts\freqtrade.exe test-pairlist -c user_data\config.json
.\venv\Scripts\freqtrade.exe list-strategies -c user_data\config.json
.\venv\Scripts\freqtrade.exe list-exchanges
.\venv\Scripts\freqtrade.exe list-pairs -c user_data\config.json --quote USDC

# Backtesting (DeskStrategy has no signals; backtest a signal strategy from
# user_data\strategies\desk\ written by the backtester agent)
.\venv\Scripts\freqtrade.exe backtesting -c user_data\config.json -s <StrategyName>

# Data availability
.\venv\Scripts\freqtrade.exe list-data -c user_data\config.json

# Desk brain tests
.\venv\Scripts\python.exe -m pytest tests\desk -q
```

Hyperliquid note: the exchange serves only the latest ~5000 candles and
Freqtrade cannot download older Hyperliquid history. Use the 1m archive for
backtesting data.

## 7. Secrets

- Hyperliquid keys: `env\.env` (gitignored) with `HYPERLIQUID_PRIVATE_KEY` and
  `HYPERLIQUID_ADDRESS`.
- Freqtrade reads `FREQTRADE__EXCHANGE__PRIVATEKEY` and
  `FREQTRADE__EXCHANGE__WALLETADDRESS`. Map the two names above into those
  variables before a live start. Dry-run needs no exchange keys.
- Never commit keys, `.env`, or `config*.json`.

## 8. Dashboard (Streamlit)

The desk dashboard lives in `dashboard.py` and runs on port **8510** (8509 is the
brk-out-bot dashboard).

```powershell
# Dependencies (already installed in the venv)
.\venv\Scripts\python.exe -m pip install -r requirements-desk.txt

# Run in a terminal (foreground: logs and errors print here, Ctrl+C to stop)
.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8510
```

### Links

- Desk dashboard (local): `http://localhost:8510`
- Desk dashboard (LAN): `http://10.0.0.200:8510`
- Freqtrade GUI (FreqUI): `http://127.0.0.1:8080` (installed). Login form:
  Bot Name = any label you like; API URL = the bot address; Username and
  Password = the `api_server` values in `user_data\config.json`.
- API health: `http://127.0.0.1:8080/api/v1/ping`

Open `http://localhost:8510`. Tabs: Open trades, Closed trades, Desk journal, Agents.
It reads the bot REST API plus the last 500 rows of
`user_data\desk\journal.jsonl` (falling back into
`user_data\desk\archive\` when the active file is shorter). A faded setup's
card shows the side the desk trades, not the technician's original side, and
a submit, pre-execute guard block, or cooldown block from the execution step
stays on that same card.
A technician reply that is not valid JSON is repaired once before it is
rejected: a missing comma, a missing `}` between objects, or an unquoted
string value such as `"rationale": Regime is trend_down ...` (the 2026-12-28
ONDO short). The repaired text still has to decode to an object. A reply
that still is not an object is fail-closed (no fade, no order) and gets a
Desk journal card: `ERROR at the technician stage` plus the parse error.
It auto-refreshes
every 30 seconds and shows times in Pacific. The Open trades table keeps the
fixed column order `pair`, `direction`, `leverage`, `stake`, `entry`, `current`,
`stop`, `fee_be_lock`, `profit USDC`, `profit %`, `Stop R`, `R now`, `Peak R`,
`Trail armed`, `liquidation`, `opened`, and defaults to descending
`profit USDC` (most profitable trade first); clicking a column header still
re-sorts the browser view. The Open trades `Trail armed`
column lights only from a stored `trail` event in `user_data\desk\stop_events.jsonl`
(`fee_be_lock` lights from `be_lock` or `trail`). Closed trades label a
`trailing_stop_loss` with only a stored `be_lock` event as
`BE lock (trailing_stop_loss)`. The Closed trades tab loads the most
recently closed trades (`order_by_id=false`), limited by the sidebar
slider (default 50), newest first, and shows the bot trade id. Raising
the slider looks further back. Loss cooldown and close sync use that
same newest-first order, so a book longer than the limit still sees a
close that just happened.

Freqtrade also ships its own GUI (FreqUI). To try it:
`.\venv\Scripts\freqtrade.exe install-ui`, then open the bot API server at
`http://127.0.0.1:8080` while the bot is running.

### LAN access (view from another machine)

- Dashboard: Streamlit listens on all interfaces, so no flag is needed.
- API: `api_server.listen_ip_address` must be `0.0.0.0` in
  `user_data/config.json` (it is now). Restart the bot to apply it.
- Firewall: open an elevated PowerShell once:

```powershell
New-NetFirewallRule -DisplayName "Freqtrade API 8080 (LAN)" -Direction Inbound -Protocol TCP -LocalPort 8080 -Action Allow -Profile Private -RemoteAddress LocalSubnet
New-NetFirewallRule -DisplayName "Desk Dashboard 8510 (LAN)" -Direction Inbound -Protocol TCP -LocalPort 8510 -Action Allow -Profile Private -RemoteAddress LocalSubnet
```

Then from the laptop (BOT-HOUSE Wi-Fi is currently 10.0.0.200; check with
`Get-NetIPAddress` if it changes):

- Dashboard: `http://10.0.0.200:8510`
- API: `http://10.0.0.200:8080/api/v1/ping` (user/password in `user_data\config.json`)

Keep these LAN-only. Never port-forward them to the internet: the API can place
orders and the dashboard has no login.
