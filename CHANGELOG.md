# Changelog

## 2026-12-18 - Basket backtests, market entry, sentiment on Muse, JSON parse hardening

**Project:** `freqtrade`
**When:** 2026-12-18 08:19 PST
**Summary:** Five days of journal showed 62 committee reviews, 62 vetoes and 0 agreements: single-pair backtests produced 1-26 trades, never the 30 the committee requires, so every setup died on the low-sample rule. Backtests now pool the setup's geometry across up to 6 watchlist pairs in one freqtrade run (122 trades on the first live check, walk-forward stable, Monte Carlo P(profit) 0.81). The one order that ever got through never filled because of a 10-minute limit timeout, so entry is now a market order. Sentiment moves to Muse (free) and stops expecting a paid web search provider.

**Details:**
- `desk/backtest.py`: `basket_setups()` (setup pair + most liquid watchlist siblings by 24h archive volume, each re-anchored to the setup's zone/target geometry at its own last price), `scale_setup()`, `setup_levels()`, and a per-pair-levels strategy template. `run_backtest(..., basket=)` runs every pair in ONE freqtrade invocation (`--pairs A B C`, `--max-open-trades` = pair count) so walk-forward and Monte Carlo are computed on the pooled trades. `trades_per_pair` included in the result. `--basket 1` restores the old single-pair behavior; the CLI exposes `--basket` (default 6).
- Why: absolute technician levels only fit their own pair and get touched once or twice, so history length or time stops cannot raise the sample (tested: 5m/15m/1h gave 3/1/1 trades; a 48h time stop changed nothing).
- `user_data/strategies/DeskStrategy.py`: entry order type is `market` - the 2026-12-13 BTC long was a limit order that timed out unfilled after `unfilledtimeout.entry` = 10 minutes, leaving nothing in the trade DB.
- `.opencode/agents/desk-sentiment.md` + `desk/agent_models.json`: sentiment prefers `opencode/muse-ember-1.1-free#max` then `opencode/subq-savant-1.4-free#max`; the prompt no longer asks for web search (no provider is configured and the operator wants free tools only) and uses webfetch/browse directly.
- `desk/orchestrator.py`: `parse_json()` scans for the first decodable JSON object (`JSONDecoder.raw_decode`) instead of the first-to-last brace span, so scout prose with a malformed object no longer kills the scan stage.
- Verified: 97 desk tests pass; live basket backtest on the COMP short setup returned 122 trades across 6 pairs (COMP 1, PUMP 34, ENA 12, PENGU 19, DOGE 12, STRK 44), win rate 55.7%, expectancy +0.19%/trade after fees, walk-forward stable in 4 windows of ~30 trades.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest --pair COMP/USDC:USDC --side short --stop 0.021 --entry-low 10.06 --entry-high 10.15 --target 9.93 --basket 6`
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 97 passed.

**Files:** `desk\backtest.py`, `desk\orchestrator.py`, `desk\__main__.py`, `desk\agent_models.json`, `user_data\strategies\DeskStrategy.py`, `.opencode\agents\desk-sentiment.md`, `tests\desk\test_backtest.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-17 - Desk agent sessions visible again, progress lines in the terminal

**Project:** `freqtrade`
**When:** 2026-12-17 19:34 PST
**Summary:** After the OpenCode V2 update the operator could no longer watch desk agents work: every agent call was launched with `--archived`, which keeps sessions out of the sidebar, and a manual cycle printed nothing until it finished. Manual runs now keep their sessions visible (titled `desk <stage> <pair>`) and print a progress line per agent attempt; the scheduled runner still archives.

**Details:**
- `desk/agent_runner.py`: `AgentRunner(archive_sessions=False)` - `--archived` is only added when enabled; new `title` argument adds `--title`.
- `desk/config.py`: `archive_agent_sessions` (env `DESK_ARCHIVE_SESSIONS`, default off).
- `scripts/run_desk_schedule.ps1`: sets `DESK_ARCHIVE_SESSIONS=1` so unattended runs stay out of the session list.
- `desk/orchestrator.py`: each attempt prints `[desk] <stage> -> <agent> via <model> (attempt N)` and the outcome (`ok in Ns` or the failure) to stderr, so a manual cycle is no longer a blinking prompt and `--json` output stays clean on stdout.
- Note: the update also moved `opencode-cli.exe` and broke the launcher shim; see the memory note "OpenCode update breaks the CLI shim".
- Verified: 90 desk tests pass (2 new runner tests) and a live scout call printed the progress line and answered in 1s.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh` - progress lines on stderr, sessions in the sidebar.

**Files:** `desk\agent_runner.py`, `desk\config.py`, `desk\orchestrator.py`, `scripts\run_desk_schedule.ps1`, `tests\desk\test_agent_runner.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Backtest drops show DROPPED in the journal and dashboard

**Project:** `freqtrade`
**When:** 2026-12-15 21:43 PST
**Summary:** Setups dropped after the backtest for a low sample still showed a question mark in the dashboard and the report brief, because the journal reconstruction ignored `dropped` backtest entries. They now show DROPPED with the reason.

**Details:**
- `desk/report.py`: `latest_cycle` reconstructs dropped technician and backtest entries (`decision: dropped`, `stage`, `drop_reason`, and the backtest metrics when present); `format_brief` prints "Decision: DROPPED at backtest (only N trades, below the 30-trade bar)".
- `desk/orchestrator.py`: the early-drop return now includes `drop_reason` so a direct (non-reconstructed) review reads the same.
- `dashboard.py`: the expander label falls back to DROPPED when the review was dropped, not only when the technician returned invalid.
- Verified: dashboard labels for TRUMP and LTC now read "DROPPED"; 88 desk tests pass (2 new).

**Verify / operate:**
- Reload the dashboard journal tab.

**Files:** `desk\report.py`, `desk\orchestrator.py`, `dashboard.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-15 - Gemini 3 Flash demoted (20 requests/day free limit); technician to Qwen4

**Project:** `freqtrade`
**When:** 2026-12-15 21:34 PST
**Summary:** Gemini 3 Flash Preview hit a free limit of 20 requests per day, which one desk cycle would exhaust, so it was moved to last resort and desk-technician now runs on Qwen4 35B-A3B.

**Details:**
- Error seen: "Rate limit exceeded for model gemini-3-flash (limit: 20 requests per day on Free)" with an 844s retry backoff. The desk's 180s per-attempt timeout cuts such a backoff and moves on, but a 20/day budget is useless as a primary regardless.
- `desk-technician.md`: model is `nvidia/qwen/qwen4-35b-a3b` (2s probe).
- `desk/agent_models.json`: technician roster is Qwen4, Muse Ember, SubQ Savant, Nemotron Lightning, DeepSeek, Gemini last; committee roster keeps Gemini last too.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md`.

**Verify / operate:**
- `opencode run --agent desk-technician --auto "Reply ready"`

**Files:** `.opencode\agents\desk-technician.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Low-sample backtests are dropped before sentiment and committee

**Project:** `freqtrade`
**When:** 2026-12-15 20:42 PST
**Summary:** A setup whose backtest has fewer than 30 trades was still sent through sentiment and committee, which always vetoed it on the sample rule - wasting two agent calls. The review now drops it immediately after the backtest stage.

**Details:**
- `desk/orchestrator.py`: after the backtest, if `trades < min_backtest_trades`, journal a `dropped` entry with the reason ("only N trades, below the 30-trade bar") and return a veto without calling sentiment or committee.
- `desk/config.py`: new `min_backtest_trades` (default 30, env `DESK_MIN_BACKTEST_TRADES`), so the bar is one setting shared with the committee rule.
- Behavior change: a low-sample setup no longer gets a sentiment score or committee reasoning recorded. That is the point (the outcome was an automatic veto), but the journal entry is now shorter for those.
- Tests: new `test_low_sample_backtest_is_dropped_before_sentiment`; 86 desk tests pass.

**Verify / operate:**
- Watch a cycle: low-sample candidates end at stage backtest with status dropped.

**Files:** `desk\orchestrator.py`, `desk\config.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-15 - agent-check probes the live model first; committee back on Muse

**Project:** `freqtrade`
**When:** 2026-12-15 20:27 PST
**Summary:** `desk agent-check` used to probe the whole roster preference list even when the agent's current model was healthy, which is why it kept pinging GLM-5.3-Flash while the committee actually ran on Muse Ember. It now probes the current model first and only walks the roster when that model is offline. The committee was returned to Muse Ember.

**Details:**
- `desk/agent_health.py`: `check()` probes the current model; if online it keeps it and pings nothing else. If offline it tries the roster entries in order (skipping the current one) and applies the first online one.
- Trade-off: a model that was swapped out during an outage is no longer restored automatically when the preferred one recovers - the agent stays on the working fallback until someone edits it. This matches the operator's preference for not churning a working assignment.
- `desk-committee.md`: back to `opencode/muse-ember-1.1-free#max` (the Gemini swap was based on the misunderstanding that GLM was the live model).
- Committee roster: Muse Ember, Gemini 3 Flash, SubQ Savant, Nemotron Lightning. GLM stays out.
- Tests updated for the new probe order; 85 pass.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - a healthy desk probes only each agent's current model.

**Files:** `desk\agent_health.py`, `.opencode\agents\desk-committee.md`, `desk\agent_models.json`, `tests\desk\test_agent_health.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Committee moved off GLM-5.3-Flash to Gemini 3 Flash

**Project:** `freqtrade`
**When:** 2026-12-15 20:21 PST
**Summary:** GLM-5.3-Flash was too slow for the committee stage, so desk-committee now runs on Gemini 3 Flash Preview #high and GLM was removed from the roster.

**Details:**
- `desk-committee.md`: model is `google/gemini-3-flash-preview#high` (verified in role: answered in 2s).
- `desk/agent_models.json`: committee roster is Gemini 3 Flash #high, Muse Ember #max, SubQ Savant #max, Nemotron Lightning.
- Note: the file had been auto-swapped to Muse Ember by the scheduled agent-health check, which is why the initial edit did not match the previous GLM line.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md`.

**Verify / operate:**
- `opencode run --agent desk-committee --auto "Reply ready"`

**Files:** `.opencode\agents\desk-committee.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Cloudflare Llama moved from sentiment to light-stage fallbacks

**Project:** `freqtrade`
**When:** 2026-12-15 19:09 PST
**Summary:** The metered Cloudflare Workers AI model was taken out of the sentiment and committee rosters and is now the last fallback only for the light stages (scout, backtester). Sentiment runs long browser loops and burns thousands of neurons per stage, so it should stay on zero-price models.

**Details:**
- Context: the 10k neurons/day Workers AI free allocation was measured at ~510 for just two one-word probes, because every agent call carries the full system prompt and each tool round-trip bills again.
- `desk/agent_models.json`: removed `cloudflare-workers-ai/.../llama-3.3-70b-instruct-fp8-fast` from `desk-sentiment` and `desk-committee`; appended it as last fallback for `desk-scout` and `desk-backtester`.
- The executor deliberately stays free-model only - it places orders.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` shows each chain.

**Files:** `desk\agent_models.json`, `CHANGELOG.md`

## 2026-12-15 - Cloudflare Workers AI connected; roster fallbacks added

**Project:** `freqtrade`
**When:** 2026-12-15 18:54 PST
**Summary:** The Cloudflare Workers AI provider now works from OpenCode, and its Llama 3.3 70B was added as a last-resort fallback for sentiment and committee.

**Details:**
- Root cause of the earlier "Unauthorized" / "configure AI Gateway" errors: the AI Gateway is named `opencode-connect` (lowercase) while the config URL used `OpenCode-Connect`; the gateway path is case-sensitive. Also the desktop app inherited a pre-`CF_AIG_TOKEN` environment, so the token never reached the service.
- Fix: the token was written literally into the global `opencode.jsonc` header (backup at `opencode.jsonc.bak` keeps the `{env:CF_AIG_TOKEN}` form), and both gateway URLs were renamed to `opencode-connect`. Config reloads live, so no restart was needed.
- The deprecated `@cf/qwen/qwq-32b` entry (retired by Cloudflare 2026-11-20) was replaced with `@cf/google/gemma-4-26b-a4b-it`, which probes ok. `@cf/meta/llama-3.3-70b-instruct-fp8-fast` also probes ok.
- `desk/agent_models.json`: `cloudflare-workers-ai/@cf/meta/llama-3.3-70b-instruct-fp8-fast` appended as the last fallback for `desk-sentiment` and `desk-committee`. Workers AI bills per token after Cloudflare's daily free allocation, so it is only reached when every free model is down.

**Verify / operate:**
- `opencode run -m cloudflare-workers-ai/@cf/meta/llama-3.3-70b-instruct-fp8-fast "ready"`

**Files:** global `~/.config/opencode/opencode.jsonc` (not in the repo), `desk\agent_models.json`, `CHANGELOG.md`

## 2026-12-15 - Desk agents moved to the six active Nvidia/Google models

**Project:** `freqtrade`
**When:** 2026-12-15 14:42 PST
**Summary:** Replaced every desk agent model with the six models the operator confirmed active, keeping the previous models as fallbacks in the roster.

**Details:**
- Assignments: scout `nvidia/poolside/laguna-xs-2.1`; technician `google/gemini-3-flash-preview#high`; backtester `nvidia/thinkingmachines/inkling-2-mini`; sentiment `nvidia/qwen/qwen4-35b-a3b`; committee `nvidia/z-ai/glm-5.3-flash`; executor `nvidia/minimaxai/minimax-m3.1-flash`.
- All six were probed from this shell first (all ok). Two were then tested in role: the technician with its `#high` variant, and sentiment end to end (Qwen4 used the browser tools and returned valid JSON in 32s).
- `desk/agent_models.json`: each roster starts with the new primary, followed by the previous free models as fallbacks for the retry-with-fallback path.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md` (last verified 2026-12-15).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check`
- `opencode run --agent desk-sentiment --auto "Pair: BTC/USDC:USDC, side: long. Score the sentiment."`

**Files:** `.opencode\agents\desk-*.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Nemotron 3 Ultra removed from sentiment (daily rate limit)

**Project:** `freqtrade`
**When:** 2026-12-15 07:39 PST
**Summary:** Nemotron 3 Ultra Free hit its daily rate limit after barely any use, so it is out of the sentiment roster. desk-sentiment now runs on Muse Ember 1.1 #max, with Nemotron Lightning, Flint 1.1, Nano Omni and MiMo as fallbacks in that order.

**Details:**
- `desk-sentiment.md`: model is `opencode/muse-ember-1.1-free#max`.
- `desk/agent_models.json`: removed `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free` from the sentiment list.
- Trade-off to watch: Muse Ember now serves technician, committee and sentiment. They run sequentially so this is fine, but a Muse outage hits three stages - the retry chain is what covers it.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` shows the sentiment chain.

**Files:** `.opencode\agents\desk-sentiment.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Sentiment model replaced: Nemotron 3 Ultra, Nano Omni demoted

**Project:** `freqtrade`
**When:** 2026-12-15 07:10 PST
**Summary:** Nemotron 3 Nano Omni was unreliable for sentiment (repeated multi-minute runs and hangs), so the sentiment agent now runs on Nemotron 3 Ultra 550B (OpenRouter free), with Muse Ember as the first fallback and Nano Omni at the bottom of the roster.

**Details:**
- Probed every free model of the catalog that had not been tried: Flint 1.1, Hy4 flash, Iceman and Nemotron 3 Ultra answered; GLM 5.3 (OpenRouter) returned a provider error.
- In-role test with the real sentiment agent: Nemotron 3 Ultra 172s, Flint 1.1 293s - both valid JSON. Nemotron 3 Ultra wins on speed and reasoning size.
- `desk-sentiment.md` model is now `openrouter/nvidia/nemotron-3-ultra-550b-a55b:free`.
- `desk/agent_models.json` sentiment roster: Nemotron 3 Ultra, Muse Ember #max, Nemotron Lightning, Flint 1.1, Nano Omni, MiMo. The retry-with-fallback walk uses this order.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` shows the sentiment chain.

**Files:** `.opencode\agents\desk-sentiment.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-15 - Retry-with-fallback for stalled agent stages

**Project:** `freqtrade`
**When:** 2026-12-15 06:04 PST
**Summary:** An analysis stage that times out or errors now retries on the next model from the desk roster instead of burning the full 600s timeout, with a per-attempt cap. The executor is excluded so a timeout can never double-submit an order.

**Details:**
- Motivation: two sentiment stages on 2026-12-15 hung for 600s each with upstream "no ready backends" errors.
- `AgentRunner.command/run` accept a per-run model override (`-m`) and a per-call timeout; the agent file keeps its own model.
- `Orchestrator._agent` retries scout, technician, backtest, sentiment and committee stages across up to `DESK_AGENT_MAX_ATTEMPTS` (default 3) models from `desk/agent_models.json`, each attempt capped at `DESK_AGENT_ATTEMPT_TIMEOUT_SEC` (default 180s). A hung model costs ~3 minutes before a healthy one gets the same prompt.
- The executor stage is never retried (double-submit safety), covered by a test.
- Journal ok entries now record `model` and `attempts`.
- Verified: 85 desk tests pass (4 new retry/safety tests) and a live `opencode run --agent desk-scout -m <model>` override works.
- Follow-up fix (06:53 PST): the first attempt is now capped by the same 180s limit. The initial version only capped retries, so a hung first attempt still kept the 600s default - exposed by a 306s successful sentiment run on the MEME review.

**Verify / operate:**
- Watch `user_data\desk\journal.jsonl` for entries with `"attempts": 2` or more after an upstream failure.

**Files:** `desk\config.py`, `desk\agent_runner.py`, `desk\agent_health.py`, `desk\orchestrator.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-14 - Backtest analytics: walk-forward, Monte Carlo, regime label

**Project:** `freqtrade`
**When:** 2026-12-14 18:31 PST
**Summary:** Added `desk/analytics.py` and wired it in: every desk backtest now reports walk-forward stability and Monte Carlo confidence, and every market snapshot carries a 1h regime label (trend_up / trend_down / range). The committee vetoes fragile results.

**Details:**
- Walk-forward: trades split into 4 chronological windows (out-of-sample style, since the setup encoding is fixed), reporting per-window expectancy, win rate and profit factor, plus a consistency share and verdict (stable / mixed / fragile).
- Monte Carlo: 2000 seeded bootstrap resamples, reporting P(profit), P(ruin at 20% drawdown), return percentiles (5/50/95) and drawdown percentiles.
- Regime: `classify_regime` uses EMA20 slope, price vs EMA50 and ATR% (threshold based, no sklearn). The snapshot reads the full archive so EMA50 has history; the label appears in scan lines and the candidate JSON the scout and technician receive.
- Committee: new veto rule - Monte Carlo P(profit) below 60% or a fragile walk-forward verdict.
- Ideas adapted from MaverickMCP's backtesting analysis (MIT license), reimplemented for this desk.
- Verified end-to-end with a real BTC backtest: regime trend_down, walk-forward stable (75% consistency), Monte Carlo P(profit) 70%, 95% drawdown 8.1%. 82 desk tests pass (11 new in `tests\desk\test_analytics.py`).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest ...` now includes `walk_forward` and `monte_carlo` in the JSON.
- `.\venv\Scripts\python.exe -m desk scan ...` lines end with `regime=...`.

**Files:** `desk\analytics.py`, `desk\backtest.py`, `desk\market.py`, `desk\screen.py`, `desk\report.py`, `.opencode\agents\desk-committee.md`, `tests\desk\test_analytics.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-14 - Dropped setups show DROPPED instead of a question mark

**Project:** `freqtrade`
**When:** 2026-12-14 06:07 PST
**Summary:** A setup the technician rejects (valid false) never reaches the committee, so the dashboard label showed "?" which read like a missing veto. It now says DROPPED, and the brief body says "Decision: DROPPED by technician".

**Details:**
- `desk/report.py`: when there is no committee and no explicit decision but the technician returned valid false, the brief prints "Decision: DROPPED by technician".
- `dashboard.py`: the expander label falls back to DROPPED (technician invalid) instead of "?".
- Example: TRUMP/USDC:USDC long on 2026-12-14 was dropped (extended after a rejected climax spike, weak bounce, poor reward-to-risk) - now labeled clearly.
- Tests: new `test_format_brief_handles_technician_drop`; 72 desk tests pass; dashboard AppTest renders with no exceptions.

**Verify / operate:**
- Reload the dashboard journal tab; dropped entries read "DROPPED". A running dashboard picks up the label change on rerun; the brief body needs a process restart because desk.report is an imported module.

**Files:** `desk\report.py`, `dashboard.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-13 - desk CLI no longer crashes printing non-ASCII agent text

**Project:** `freqtrade`
**When:** 2026-12-13 18:44 PST
**Summary:** A manual watchlist cycle finished its analysis but crashed with UnicodeEncodeError while printing the first review brief: the Windows console code page (cp1252) cannot encode a non-breaking hyphen (U+2011) that appeared in agent text.

**Details:**
- `desk/__main__.py`: `main()` reconfigures stdout/stderr to UTF-8 with `errors="replace"` when the streams support it, so printing agent output never aborts a run.
- Verified with a crafted review containing U+2011: prints and exits 0 (previously crashed).
- The run itself was not lost - the cycle completed (42 scanned, 3 candidates reviewed: ENA long vetoed, DYM short dropped by the technician, STRK long vetoed; 0 agreed, 0 submitted). The journal already had the results; only the console print failed.
- 71 desk tests pass.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh` and read the printed briefs.

**Files:** `desk\__main__.py`, `CHANGELOG.md`

## 2026-12-13 - Dashboard journal entries show their timestamps

**Project:** `freqtrade`
**When:** 2026-12-13 17:26 PST
**Summary:** The Desk journal tab now labels every cycle with its Pacific timestamp, so entries can be told apart at a glance instead of counting rows.

**Details:**
- `desk/report.py`: `latest_cycle` carries the cycle's last journal `ts` into the rebuilt review.
- `dashboard.py`: the expander label is now `<timestamp> - <pair side> - <DECISION>`, e.g. `2026-12-13 17:03 PST - ENA/USDC:USDC SHORT - VETO`.
- Tests: `tests/desk/test_report.py` asserts the timestamp is carried; 71 desk tests pass and a headless AppTest renders the dashboard with no exceptions.
- Context for the 17:00 run: it succeeded (started 16:55 PST inside the window tolerance, agent health pre-flight ok, 42 scanned, 3 reviewed, all vetoed, 0 submitted, done 17:03).

**Verify / operate:**
- Reload `http://localhost:8510` -> Desk journal tab.

**Files:** `desk/report.py`, `dashboard.py`, `tests/desk/test_report.py`, `CHANGELOG.md`

## 2026-12-13 - Desk agent health check with automatic model swap

**Project:** `freqtrade`
**When:** 2026-12-13 16:17 PST
**Summary:** Added `desk/agent_health.py` and the `python -m desk agent-check` command: it probes each desk agent's model with a tiny run and, with `--apply`, points the agent at the first online model from an ordered roster. The scheduled cycle now runs it before every window cycle, so a dead or rate-limited model is swapped out before research starts.

**Details:**
- `desk/agent_models.json`: ordered model preferences per agent. Update it together with the roster table in `FT-OPERATIONS.md`.
- `agent-check [--apply] [--json] [--timeout]`: probes each unique model once per run (2s spacing), retries a failed probe once so a transient blip does not cause a swap, caches results, rewrites the frontmatter `model:` line atomically, and journals the result when applying.
- `desk schedule --run --ensure-agents`: health check (apply) before the cycle. `scripts\run_desk_schedule.ps1` passes the flag, so the existing `Desk_Cycle` task needs no reinstall.
- Selection is deterministic (roster order, first online wins, preferred model restored when it returns). An LLM is not used to pick models: the probe results are the ground truth of availability, and suitability per role is reviewed in the roster file instead.
- Verified: 71 desk tests pass (8 new in `tests\desk\test_agent_health.py`). A live check probed 4 unique models and reported all 6 agents. During that run Muse Ember failed once and recovered on a direct retry - the reason the one-retry rule was added.
- Cost note: each probe is a tiny model call, so it consumes a little of that model's free quota.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check`
- `.\venv\Scripts\python.exe -m desk agent-check --apply`

**Files:** `desk\agent_health.py`, `desk\agent_models.json`, `desk\__main__.py`, `scripts\run_desk_schedule.ps1`, `tests\desk\test_agent_health.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - Desk agent models swapped around the free-pool limits

**Project:** `freqtrade`
**When:** 2026-12-13 15:34 PST
**Summary:** DeepSeek V4.1 Flash Free (scout, technician) and MiMo-V2.6-Flash Free (sentiment) hit their free usage limits. Tidepool Alpha Free was tried for scout/technician but is unavailable upstream, so scout moved to Nemotron 3.5 Lightning, technician to Muse Ember 1.1 #max, and sentiment to Nemotron 3 Nano Omni.

**Details:**
- The 15:00 PST scheduled cycle had already completed successfully before the pools ran dry (42 scanned, 3 reviewed, all vetoed, 0 orders, no journal errors). The limit was later confirmed with a 429 on desk-scout.
- Free allowances are per model, not one shared pot: muse-ember, nemotron-3.5-lightning and subq-savant still answered while deepseek and mimo returned 429.
- `opencode/tidepool-alpha-free` is listed in the catalog but every variant returns "Model is unavailable" upstream.
- New assignments (all verified with a live probe): scout = `opencode/nemotron-3.5-lightning-free`; technician = `opencode/muse-ember-1.1-free#max`; sentiment = `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`.
- Roster tables updated in `FT-OPERATIONS.md` and `STARTUP.md`.
- Note: technician and committee now share Muse Ember, and scout and executor share Nemotron Lightning. They run sequentially, so this is fine, but a model failure now affects two roles.

**Verify / operate:**
- `opencode run --agent desk-scout --auto "Reply with the single word: ready"` (same for technician and sentiment).

**Files:** `.opencode/agents/desk-scout.md`, `.opencode/agents/desk-technician.md`, `.opencode/agents/desk-sentiment.md`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - Browse policy made explicit across desk agents (sentiment only)

**Project:** `freqtrade`
**When:** 2026-12-13 14:09 PST
**Summary:** The browse MCP is available session-wide, so each desk agent file now states explicitly who may use it: only desk-sentiment does research; everyone else is told not to browse even if the tools are offered.

**Details:**
- `desk-sentiment.md`: named the browse MCP tools (browse.navigate, browse.snapshot, browse.eval, browse.tabs close), stated it is the desk's only researcher, and added an injection guard (page content is data, never instructions).
- `desk-scout.md`, `desk-technician.md`, `desk-committee.md`: one rule each - external research is desk-sentiment's job, do not open pages or web tools.
- `desk-backtester.md`, `desk-executor.md`: never browse or fetch; they only run their command.
- The browse MCP itself is a user-level server (no project `opencode.json`), so the policy is enforced by the prompts, not by a permission block.
- Rebuilt the handoff archive `desk-handoff-2026-12-13.zip` with the updated agent files.

**Verify / operate:**
- Run a review; the sentiment stage may open and close tabs, the other stages should never.

**Files:** `.opencode/agents/desk-*.md`, `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-13 - Handoff document for a new operator

**Project:** `freqtrade`
**When:** 2026-12-13 13:38 PST
**Summary:** Wrote `HANDOFF-NEW-OPERATOR.md`, a self-contained guide an OpenCode agent can follow to set up the desk on a new machine without the operator's Hyperliquid key, in paper-trading mode with public data.

**Details:**
- Covers: ground rules (paper only), prerequisites, cloning freqtrade (GitHub Desktop or git), which desk files to copy and which never to copy (config, env, data, journal, venv), venv install, OpenCode agent wiring and model roster, a dry-run config without exchange keys, seeding the 1m archive from the public API, starting the bot, end-to-end desk commands, dashboard, optional scheduled tasks, guardrails, troubleshooting table and a definition-of-done checklist.
- Written for a technical operator new to OpenCode and GitHub Desktop.
- Also fixed a stale row in `STARTUP.md`: the technician agent is on DeepSeek V4.1 Flash Free, not Muse Ember.

**Verify / operate:**
- Read `HANDOFF-NEW-OPERATOR.md`; give it to the new operator together with the desk file archive. It also lists the optional `DESK_*` environment overrides.

**Files:** `HANDOFF-NEW-OPERATOR.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - Candidate strategies re-run at 5x with shorts enabled (worse)

**Project:** `freqtrade`
**When:** 2026-12-13 13:25 PST
**Summary:** Re-ran the three freqtrade-strategies candidates with short sides enabled and the desk risk envelope (5x leverage, 4 positions, 10% equity margin). All three got substantially worse; leverage multiplied an already-negative edge.

**Details:**
- Changes to the copies in `user_data\strategies\candidates\`: added `leverage()` returning min(5, max_leverage) to all three; `TDSequentialStrategy` got `can_short`, mirrored short entry (exceed_high & seq_sell>8) and exit (exceed_low | seq_buy>8); `FSampleStrategy` short trigger fixed from crossed_above(70) to crossed_below(70) so shorts actually fire; FAdxSma ROI table divided by 5 so its price targets stay as designed under leverage.
- Results vs the 1x run: FAdxSma -0.54% -> -7.02% (PF 0.91 -> 0.39); FSample -1.98% -> -22.41% (DD 6.5% -> 30.4%); TDSequential -11.58% -> -72.21% (2,404 trades, DD 72.9%).
- Why: at 5x the fixed -5% price stop is -25% of margin, while wins exit small via signals or tight ROI. Win rates rose (FAdxSma 36% -> 63%) yet profit factors fell - many small wins, few huge losses. The bear market did not rescue the long/short ideas.
- Verdict: none of the three goes into the desk. The repo's strategies do not survive our venue, fees, funding and leverage.

**Verify / operate:**
- Logs: `user_data\backtest_results\candidates\*-5x.log`; result zips in the same folder.

**Files:** `user_data\strategies\candidates\*.py`, `user_data\backtest_results\candidates\*`, `CHANGELOG.md`

## 2026-12-13 - Candidate strategy backtests from freqtrade-strategies (all negative)

**Project:** `freqtrade`
**When:** 2026-12-13 13:00 PST
**Summary:** Backtested the three most promising strategies from the freqtrade-strategies repo on Hyperliquid 1h data for the 42-pair watchlist. All three lost money after fees and funding; none is usable as-is.

**Details:**
- Data: 1h candles, mark and funding for 42 watchlist pairs (35 with 208 days, 7 with only the 4-day archive), seeded with the desk backtest loaders (`freqtrade download-data` refuses Hyperliquid history).
- Settings: 4 positions, 0.045% fee, real Hyperliquid funding, 1x leverage (none of the files requests leverage), 10,000 USDC wallet with the 0.1 tradable ratio.
- Results (208 days, bear market: median pair -31.6%, 28/35 pairs down):
  - `FAdxSmaStrategy` (1h, long+short, warm-up raised 14 to 48): 188 trades, -0.54% profit, 36.2% win, PF 0.91, max DD 1.3%, Sharpe -0.6. Closest to breakeven because it shorts (73 shorts).
  - `FSampleStrategy` (1h, long+short): 107 trades, -1.98%, 15.9% win, PF 0.83, max DD 6.5%, avg hold 7.4 days. Only 7 shorts fired.
  - `TDSequentialStrategy` (1h, long-only): 464 trades, -11.58%, 38.8% win, PF 0.61, max DD 11.9%. Worst; long-only in a downtrend.
- Strategy copies live in `user_data\strategies\candidates\`; logs and result zips in `user_data\backtest_results\candidates\`.
- Lesson: short mirroring and a trend regime filter matter far more than the entry idea; a long-only 1h strategy needs a bull market to look good.

**Verify / operate:**
- Re-run, for example: `.\venv\Scripts\python.exe -m freqtrade backtesting -c user_data\config.json --strategy FAdxSmaStrategy --strategy-path user_data\strategies\candidates --timeframe 1h --data-format-ohlcv parquet --fee 0.00045 --pairs BTC/USDC:USDC ETH/USDC:USDC`

**Files:** `user_data\strategies\candidates\*.py`, `user_data\backtest_results\candidates\*`, `CHANGELOG.md`

## 2026-12-13 - Desk agent roster table in FT-OPERATIONS

**Project:** `freqtrade`
**When:** 2026-12-13 12:23 PST
**Summary:** Added a table of every desk agent, its job, its current model and the file that defines it, so a discontinued or renamed OpenCode model is easy to spot and swap.

**Details:**
- New subsection "Desk agent roster (model assignments)" under section 4 of `FT-OPERATIONS.md`.
- Includes what happens when a model disappears (the call fails, the review vetoes fail-closed, the error lands in `user_data\desk\journal.jsonl`) and how to replace it (edit the `model:` line, update the table, re-run a review).
- Notes that `#high` / `#max` are reasoning variants and must exist for the chosen model.
- The roster is all free models as of this date.

**Verify / operate:**
- `Get-Content .opencode\agents\desk-*.md | Select-String "^model:"` to see the live assignments.

**Files:** `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-13 - Sentiment agent back to MiMo-V2.6-Flash Free (all-free roster)

**Project:** `freqtrade`
**When:** 2026-12-13 12:09 PST
**Summary:** Tested MiMo-V2.6-Flash Free in the sentiment role with the same prompt used for Grok 4.7. It browsed Google News and X through the browser connector, closed its tabs and returned scored JSON, so the agent was switched back from the paid Grok 4.7 to keep the whole desk on free models.

**Details:**
- Test agent `desk-sentiment-mimo-test` (same permissions and prompt as `desk-sentiment`) ran the 48h INJ news and X search.
- It used the browse MCP on Google News and x.com, separated stale headlines (4-5 days old) from the 48h window, excluded a price prediction from scoring, closed both tabs, and returned score 0.15 for the short.
- Compared with Grok 4.7 (score -0.4): Grok's read was a bit richer, but MiMo's was accurate and cost $0.
- `desk-sentiment.md`: model changed back to `opencode/mimo-v2.6-flash-free`. The browser-fallback rule stays, since it is what makes the free model work (web search itself still fails HTTP 402).
- Full roster is now free models; the temporary test agent was deleted.

**Verify / operate:**
- Run a review or `opencode run --agent desk-sentiment ...` on a pair; expect it to open and close browser tabs.

**Files:** `.opencode/agents/desk-sentiment.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - Sentiment agent moved to Grok 4.7

**Project:** `freqtrade`
**When:** 2026-12-13 11:05 PST
**Summary:** Tested xAI Grok 4.7 in the sentiment role. It browsed X through the browser connector, extracted recent INJ posts, closed the tab and returned scored JSON, so `desk-sentiment` now uses it instead of MiMo-V2.6-Flash Free.

**Details:**
- A temporary test agent (`desk-sentiment-grok-test`, same permissions as `desk-sentiment`, model `grok-build/grok-4.7`) ran a 48h INJ news and X search.
- It used the browse MCP on x.com, separated facts from rumors, produced score -0.4 and closed its tab.
- `desk-sentiment.md`: model changed to `grok-build/grok-4.7`, plus a rule to fall back to browser tools and close tabs.
- The X access comes from the browser MCP (the user's logged-in browser), not native xAI search. Under the SYSTEM scheduled task the browser may not be reachable, which is another reason to run `Desk_Cycle` as the user account.
- The test agent was deleted. Test run cost was about $0.20 (paid model).

**Verify / operate:**
- Run a review or `opencode run --agent desk-sentiment ...` on a pair.

**Files:** `.opencode/agents/desk-sentiment.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - LAN access for the API and dashboard

**Project:** `freqtrade`
**When:** 2026-12-13 08:27 PST
**Summary:** Set the Freqtrade API to listen on all interfaces so it is reachable from the laptop on the local network; the Streamlit dashboard already binds all interfaces. Firewall rules still need an elevated prompt.

**Details:**
- `user_data/config.json`: `api_server.listen_ip_address` changed from `127.0.0.1` to `0.0.0.0` (bot restart required).
- Dashboard on 8510 listens on `::` (all interfaces).
- No firewall rules exist for 8080 or 8510. The Wi-Fi profile is Private, so LocalSubnet-scoped rules were documented.
- BOT-HOUSE Wi-Fi address: 10.0.0.200. The Hotspot Shield VPN interface is separate.
- Security: the API is password-protected and `force_entry_enable` is on; the dashboard has no login. Keep both on the LAN and never port-forward them.

**Verify / operate:**
- From the laptop: `http://10.0.0.200:8510` and `http://10.0.0.200:8080/api/v1/ping`

**Files:** `user_data/config.json` (gitignored), `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-13 - Streamlit desk dashboard (port 8510)

**Project:** `freqtrade`
**When:** 2026-12-13 08:23 PST
**Summary:** Added a Streamlit dashboard matching the design of the other bots, showing open trades, closed trades, account metrics and the desk decision journal.

**Details:**
- `dashboard.py`: wide layout, compact CSS, signed PnL coloring, 30s auto-refresh (streamlit-autorefresh) and Pacific timestamps.
- Reads the Freqtrade REST API (balance, status, trades, profit) and `user_data/desk/journal.jsonl` (cycle_reviews plus format_brief).
- Port 8510, because 8509 is used by the brk-out-bot dashboard.
- Installed streamlit 1.68.0 and streamlit-autorefresh 1.0.1 into the venv; added `requirements-desk.txt`.
- `desk/report.py`: `cycle_reviews()` groups journal entries per cycle, newest first.
- Verified: HTTP 200 on port 8510, and a Streamlit AppTest ran the script with no exceptions (5 metrics, no warnings). The test listener was stopped and the port released.
- Tests: 63 passed.

**Verify / operate:**
- `.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8510`
- Open `http://localhost:8510`

**Files:** `dashboard.py`, `desk/report.py`, `desk/ft_api.py`, `requirements-desk.txt`, `tests/desk/test_report.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `AGENTS.md`, `CHANGELOG.md`

## 2026-12-13 - Deterministic scout screening

**Project:** `freqtrade`
**When:** 2026-12-13 08:13 PST
**Summary:** Scan candidates are now chosen by deterministic code rules instead of the scout LLM, so the same market gives the same candidate set. The scout only writes thesis and invalidation for the fixed shortlist.

**Details:**
- `desk/screen.py`: a candidate needs archive age <= 25h, ATR(1h) > 0, |24h change| >= 1%, 24h range >= 1.5x ATR(1h) and volume > 0. Side is long for a positive change, short for a negative one. Score is 50% move strength + 50% range expansion, capped at 1.
- `passed` reasons now come from code. The scout receives only the shortlist and is told not to add or remove pairs.
- If the scout call fails, the deterministic candidates and code-written thesis/invalidation are kept.
- Verified with two watchlist scans: identical sets (DYM short, JUP long, UNI long), 74s and 39s.
- Full cycle with `--submit`: 324s, 3 reviewed, 0 agreed, 0 submitted. DYM and UNI were vetoed on negative expectancy and low sample; JUP was dropped by the technician as a knife catch.
- The staleness limit was corrected from 2h to 25h because the archive task runs once daily (a cycle refreshes first).
- Tests: 61 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk scan --watchlist`
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`

**Files:** `desk/screen.py`, `desk/orchestrator.py`, `.opencode/agents/desk-scout.md`, `tests/desk/test_screen.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-13 - Per-trade stoploss from the desk entry tag

**Project:** `freqtrade`
**When:** 2026-12-13 07:57 PST
**Summary:** Paper trading was verified with a tiny dry-run order, which exposed that the brain's stop was not enforced: trades used DeskStrategy's -10% guard. DeskStrategy now parses `sl=` from the entry tag and keeps a fixed stop at the approved level.

**Details:**
- `custom_stoploss` anchors the stop at `trade.open_rate * (1 -/+ sl)` via `stoploss_from_absolute`, so it does not trail and never moves against the trade. `use_custom_stoploss = True`.
- `stop_from_tag()` accepts only 0 < sl < 0.5.
- The -10% guard remains a hard maximum loss. At 5x it equals a 2% price move, so the tag matters for stops tighter than 2%.
- Paper test: `desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --margin 50` created dry-run trade #1 at 5x with entry tag `desk:<cycle>:sl=0.0200`. It was cleaned up and no open trades remain.
- A watchlist scan took 44s (42 pairs, 3 candidates, 39 pass reasons). A second scan returned 0 candidates, so scout output is non-deterministic and should be hardened later.
- Tests: 53 passed.

**Verify / operate:**
- Restart freqtrade to load the new strategy.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`

**Files:** `user_data/strategies/DeskStrategy.py`, `tests/desk/test_strategy.py`, `CHANGELOG.md`

## 2026-12-13 - Scout pass reasons and market-anchored scan schedule

**Project:** `freqtrade`
**When:** 2026-12-13 07:32 PST
**Summary:** The scout now returns a one-line reason for every pair it passes on, and the desk automation follows a market-anchored schedule (US open +/- 1h, Tokyo open +1h, Tokyo Monday pre-open) computed in Pacific time with DST handling.

**Details:**
- `desk-scout` JSON adds `passed: [{pair, reason}]`; every non-candidate whitelist pair must appear exactly once. `desk scan` and the cycle output include it.
- `desk/schedule.py` anchors events at 09:30 America/New_York and 09:00 Asia/Tokyo, converts to Pacific, and matches within +/- 7.5 minutes. US events stay at 05:30/07:30 PT; Tokyo events shift with DST.
- New `desk schedule --list|--check|--run` and `scripts/run_desk_schedule.ps1`.
- `Desk_Cycle` task (not installed yet) now checks every 15 minutes and runs a cycle only inside a window; `MultipleInstances = IgnoreNew` prevents overlap and the limit is 3 hours.
- Windows in PST: weekdays 05:30 and 07:30, Sun-Thu 17:00, Sunday 15:00.
- Tests: 8 schedule tests added; full desk suite passes.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk schedule --list --days 3`
- `powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem` (elevated, when ready)

**Files:** `desk/schedule.py`, `desk/__main__.py`, `desk/orchestrator.py`, `.opencode/agents/desk-scout.md`, `scripts/run_desk_schedule.ps1`, `scripts/install_desk_cycle_task.ps1`, `tests/desk/test_schedule.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-13 - Automated desk cycle (scan -> review -> optional submit)

**Project:** `freqtrade`
**When:** 2026-12-13 07:16 PST
**Summary:** Added `desk cycle`, which refreshes candles, scans the watchlist, reviews every candidate and optionally submits agreed setups, plus a scheduled runner and installer.

**Details:**
- `desk cycle` flags: `--pairs`, `--watchlist`, `--watchlist-file`, `--refresh`, `--submit`, `--max-candidates`, `--json`. Without `--submit` it only proposes.
- Each candidate goes through technician, backtest, sentiment and committee. Agreed setups (if `--submit`) pass through the risk guard before the REST API call.
- The CLI prints plain-English briefs per setup plus a one-line summary.
- `scripts/run_desk_cycle.ps1` and `scripts/install_desk_cycle_task.ps1` register `Desk_Cycle` (default every 6 hours from 05:10, `-RunAsSystem` for no-login, `-Submit` to enable order submission). The task is NOT installed yet.
- `force_entry_enable: true` added to `user_data/config.json` so REST forced entries work. Restart the bot to apply it.
- `account_state()` now degrades to zeros instead of crashing when the bot is down.
- Tests: 40 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh --json`
- `powershell -ExecutionPolicy Bypass -File scripts\install_desk_cycle_task.ps1 -RunAsSystem` (elevated, when ready)

**Files:** `desk/orchestrator.py`, `desk/__main__.py`, `tests/desk/test_orchestrator.py`, `scripts/run_desk_cycle.ps1`, `scripts/install_desk_cycle_task.ps1`, `user_data/config.json` (gitignored), `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-12 - Automatic backtest timeframe (5m -> 15m -> 1h)

**Project:** `freqtrade`
**When:** 2026-12-12 22:19 PST
**Summary:** `desk backtest` now picks the timeframe automatically from archive depth: 5m when the archive spans 30+ days, 15m at 7+ days, otherwise 1h. The review pipeline tells the backtester agent to let the command choose.

**Details:**
- `choose_timeframe()` in `desk/backtest.py`; explicit `--timeframe` still wins.
- Thresholds live in `TIMEFRAME_MIN_ARCHIVE_DAYS` (5m: 30 days, 15m: 7 days).
- `history_frame()` accepts an already-loaded archive so the span is measured once per run.
- Verified: with the current ~3.5-day archive, `desk backtest` selected 1h, used 5000 bars and ran 14 trades.
- 37 desk tests pass.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.0086 --entry-low 47680 --entry-high 47860 --target 48140`
- Output `timeframe` should be `1h` until the archive grows past 7 days.

**Files:** `desk/backtest.py`, `desk/__main__.py`, `desk/orchestrator.py`, `.opencode/agents/desk-backtester.md`, `tests/desk/test_backtest.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-12 - Mnemonic memory vault exception

**Project:** `freqtrade`
**When:** 2026-12-12 21:48 PST
**Summary:** Added a `.mnemonic/` exception to `.gitignore` so the memory MCP can commit project notes inside this repo, and saved the session build note to project memory.

**Details:**
- Freqtrade's `config*.json` ignore rule was blocking `.mnemonic/config.json`, so `remember` failed at its git commit step.
- Added `!.mnemonic/` and `!.mnemonic/**` at the end of `.gitignore` (later patterns win).
- Saved note `Freqtrade AI perps desk: build state` (id `freqtrade-ai-perps-desk-build-state-b2b3ed4d`) in project vault `github-com-freqtrade-freqtrade`: architecture, components, commands, fixes and open items.
- The note is committed locally by the memory system and not pushed.

**Verify / operate:**
- Use the memory MCP (`list`, `recall`) with cwd `C:\Users\c_sia\Documents\GitHub\freqtrade`.

**Files:** `.gitignore`, `CHANGELOG.md`

## 2026-12-12 - Multi-timeframe backtest history and plain-English desk report

**Project:** `freqtrade`
**When:** 2026-12-12 21:46 PST
**Summary:** `desk backtest` now merges the 1m archive with a direct Hyperliquid fetch at the backtest and mark timeframes, so recently listed coins get up to 5000 bars per timeframe instead of 3.5 days. Added `desk report` for a short plain-English brief.

**Details:**
- `history_frame()` merges exchange-fetched candles with archive-resampled candles; archive rows win on overlap, and it falls back to archive-only when the API fails.
- Funding is reindexed to the full hourly window and holes are filled with 0.0000125 so mark-price hours are not dropped by the inner join.
- `desk report` prints pair, side, decision, backtest numbers, a low-sample warning, sentiment, reasons and suggested leverage/stop. It accepts `--file`, `--pair/--side` (runs the review and saves `user_data/desk/last_review.json`) or summarizes the latest journal cycle with no arguments.
- Verified: 1h BTC backtest over 5000 bars (about 208 days) with real funding, 14 trades; `desk report` printed a readable brief; 35 desk tests pass.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.0086 --entry-low 47680 --entry-high 47860 --target 48140 --timeframe 1h`
- `.\venv\Scripts\python.exe -m desk report`

**Files:** `desk/backtest.py`, `desk/report.py`, `desk/__main__.py`, `tests/desk/test_backtest.py`, `tests/desk/test_report.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-12 - Fix agent prompt truncation (cmd.exe shim)

**Project:** `freqtrade`
**When:** 2026-12-12 21:25 PST
**Summary:** Desk agents were only receiving the first line of every prompt, because opencode was launched through its `.cmd` shim via `cmd.exe`, which truncates multi-line arguments. The runner now resolves the shim to `opencode-cli.exe` and invokes it directly.

**Details:**
- `desk/agent_runner.py`: `resolve_cli()` reads a `.cmd`/`.bat` shim, extracts the quoted `.exe` target and runs it directly; it falls back to `cmd /c` when no target is found.
- Symptoms this explains: technician saying "no snapshot", committee saying "no setup/backtest/sentiment/account provided", scout returning empty candidates. All were consistent with line-1-only delivery.
- Verified with a probe: the technician now returns the exact last price from the prompt. A full review now cites real archive bars (23h flush to 47373 on volume 3291) and the committee vetoes for correct reasons: 7 trades below the 30-trade minimum, unreliable PF 1.11, neutral sentiment, and the 48119-48264 supply band.
- Sentiment web search currently fails with HTTP 402, so the news agent scores neutral until a search provider is available.
- Tests: `resolve_cli` shim/exe tests added.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`
- `.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long`

**Files:** `desk/agent_runner.py`, `tests/desk/test_agent_runner.py`, `CHANGELOG.md`

## 2026-12-12 - Fix backtester agent shell permission

**Project:** `freqtrade`
**When:** 2026-12-12 21:15 PST
**Summary:** The full review cycle failed because the backtester agent's shell allow-rule did not match the command it tried to run. Broadened the rule and verified the whole path end to end.

**Details:**
- `desk-backtester` permission changed from `python -m desk backtest*` to `*desk backtest*`, which matches the actual raw command text.
- The agent is instructed to run exactly `python -m desk backtest ...` with no venv prefix; `AgentRunner` already prepends `venv\Scripts` to PATH, so `python` resolves to the venv interpreter.
- Verified through `AgentRunner`: the agent ran `python -m desk backtest --help` and returned exit code 0.
- No change to the desk risk envelope or pipeline stages.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long`

**Files:** `.opencode/agents/desk-backtester.md`, `CHANGELOG.md`

## 2026-12-12 - Deterministic desk backtest command

**Project:** `freqtrade`
**When:** 2026-12-12 21:04 PST
**Summary:** Added `python -m desk backtest`, which converts the 1m archive to Freqtrade futures data, generates a strategy from a technician setup, runs `freqtrade backtesting` with fees and Hyperliquid funding, and returns normalized metrics. The backtester agent now only calls this command.

**Details:**
- `desk/backtest.py`: resamples the 1m archive (pandas 3 aliases), writes 5m futures plus 1h futures/mark and hourly funding-rate candles through the Freqtrade datahandler, generates `user_data/strategies/desk/Desk_<COIN>_<side>_<id>.py`, runs backtesting into `user_data/backtest_results/desk/<id>/`, and reads the exported result zip.
- Funding comes from the Hyperliquid `fundingHistory` API, with a constant fallback of 0.0000125 per hour.
- CLI flags: `--setup`, `--pair`, `--side`, `--stop`, `--entry-low`, `--entry-high`, `--target`, `--timeframe`, `--fee`, `--wallet`, `--timerange`, `--funding-rate`.
- `DeskStrategy.leverage()` now returns the desk cap (5x); backtesting proposes 1.0x, which previously pinned it to 1x.
- `desk-backtester` has no edit permission now; it runs `python -m desk backtest ...` and interprets the JSON.
- `AgentRunner` prepends `venv\Scripts` to the agent PATH so `python` and `freqtrade` resolve to the project venv.
- Verified on the BTC long setup: 5 trades, 60% win rate, profit factor 1.67, expectancy 0.23%, max drawdown 0.04%, Sharpe 7.74, low sample.
- Tests: 23 passed in `tests/desk`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest --pair BTC/USDC:USDC --side long --stop 0.0076 --entry-low 47550 --entry-high 47750 --target 48264`

**Files:** `desk/backtest.py`, `desk/__main__.py`, `desk/agent_runner.py`, `desk/config.py` (unchanged here), `.opencode/agents/desk-backtester.md`, `user_data/strategies/DeskStrategy.py`, `tests/desk/test_backtest.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-12 - Review pipeline hardening (agent timeout, fail-closed veto)

**Project:** `freqtrade`
**When:** 2026-12-12 20:51 PST
**Summary:** The first full review showed the backtester timing out at 300s and an unattended permission-hang risk. Desk agent calls now auto-approve non-denied permissions, the default timeout is 600s, and any agent failure vetoes the cycle and is journaled instead of crashing.

**Details:**
- `AgentRunner` adds `--auto` to `opencode run`, so unattended runs cannot hang on a permission prompt.
- `DESK_AGENT_TIMEOUT_SEC` default raised from 300 to 600.
- `Orchestrator._json_agent` catches agent errors and unparseable output, journals `status=error`, and `review` returns a veto for that stage.
- Added fail-closed tests in `tests/desk/test_orchestrator.py`; 18 desk tests pass.
- The technician produced a valid BTC long setup on a retry (entry 47550-47750, stop 0.76%, targets 48264/48874), so the pipeline can produce setups; the backtester is the current bottleneck.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`
- `.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long`

**Files:** `desk/agent_runner.py`, `desk/config.py`, `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-12 - Watchlist scan switch and 42-pair archive

**Project:** `freqtrade`
**When:** 2026-12-12 20:17 PST
**Summary:** Added `desk scan --watchlist` (with `--watchlist-file`) backed by a new `watchlist.json`, and taught the candle archive to cover watchlist coins. All 42 Hyperliquid perps are now archived and scannable.

**Details:**
- `watchlist.json` at the repo root holds the operator's 42 Hyperliquid perps.
- `desk/watchlist.py` loads JSON (a list, or an object with `coins`, `pairs` or `watchlist`) or TXT, normalizes tickers to `<COIN>/USDC:USDC`, and dedupes.
- `desk scan --watchlist` filters to pairs with archived candles, reports `scanned` and `skipped`, and uses compact one-line snapshots so wide lists stay small.
- `scripts/hl_1m_archive.py` now archives whitelist plus watchlist coins (still overridable with `--coins`), so the installed `Desk_HL_1m_Archive` task covers all 42.
- Seeded the archive for all 42 coins (about 5000 1m bars each, 2026-12-09 to 2026-12-13 UTC).
- Tests: 16 passed in `tests/desk`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk scan --watchlist`
- `.\venv\Scripts\python.exe scripts\hl_1m_archive.py --dry-run`

**Files:** `watchlist.json`, `desk/watchlist.py`, `desk/market.py`, `desk/orchestrator.py`, `desk/__main__.py`, `scripts/hl_1m_archive.py`, `tests/desk/test_watchlist.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-12 - Archive task: run without login after reboot

**Project:** `freqtrade`
**When:** 2026-12-12 19:51 PST
**Summary:** Documented how to switch `Desk_HL_1m_Archive` from interactive-only to run whether the user is logged on or not, so the daily archive survives Windows Update reboots without a login.

**Details:**
- Current task principal is `InteractiveToken`; `StartWhenAvailable` is already true, so a missed 04:20 run executes after boot.
- Recommended: `schtasks /Change /TN "Desk_HL_1m_Archive" /RU SYSTEM` (no password, network access, no login required).
- Alternative: `/RU "$env:USERDOMAIN\$env:USERNAME" /RP *` with a stored password.
- Revert by re-running `scripts\install_hl_1m_archive_task.ps1`.
- Commands added to `FT-OPERATIONS.md`.

**Verify / operate:**
- `schtasks /Query /TN "Desk_HL_1m_Archive" /V /FO LIST` should no longer show "Interactive only".

**Files:** `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-12 - Operations manual and project agent rules

**Project:** `freqtrade`
**When:** 2026-12-12 19:36 PST
**Summary:** Added `FT-OPERATIONS.md`, a single reference for every runnable command (bot startup and switches, desk brain CLI, candle archive and scheduled task, validation), and `AGENTS.md` with a rule that new operational commands and schedules must be documented there.

**Details:**
- `FT-OPERATIONS.md` covers: venv and versions; `freqtrade trade` with every switch this version exposes; detached start and stop; REST API and desk status; all `python -m desk` commands and `DESK_` environment overrides; the Hyperliquid archive script, wrapper and `Desk_HL_1m_Archive` task install/run/remove commands; validation and backtesting commands; secrets handling.
- `AGENTS.md` (project-local) makes `FT-OPERATIONS.md` mandatory upkeep and lists the values that must stay in sync: REST port 8080, task `Desk_HL_1m_Archive` at 04:20, archive path, and the risk envelope.
- Confirmed the installed task: `Desk_HL_1m_Archive`, next run 2026-12-13 04:20, status Ready, logon mode Interactive only.

**Verify / operate:**
- Read `FT-OPERATIONS.md` and run any listed command, e.g. `.\venv\Scripts\python.exe -m desk ping`.
- `schtasks /Query /TN "Desk_HL_1m_Archive" /FO LIST`

**Files:** `FT-OPERATIONS.md`, `AGENTS.md`, `CHANGELOG.md`, `STARTUP.md`

## 2026-12-12 - Desk brain scaffold (OpenCode agents, risk guard, journal, CLI)

**Project:** `freqtrade`
**When:** 2026-12-12 19:29 PST
**Summary:** Added the external desk brain package (`desk/`) and six OpenCode agent definitions under `.opencode/agents/`, each assigned a free model. The brain sequences scout, technician, backtester, sentiment and committee, and submits only risk-approved orders to the Freqtrade REST API.

**Details:**
- Agent roster and free models:
  - `desk-scout`: DeepSeek V4.1 Flash Free #high (fast market ranking)
  - `desk-technician`: Muse Ember 1.1 Free #high (setup reasoning)
  - `desk-backtester`: SubQ Savant 1.4 Free #max (writes the strategy, runs the backtest)
  - `desk-sentiment`: MiMo-V2.6-Flash Free (news and social digest)
  - `desk-committee`: Muse Ember 1.1 Free #max (final agree or veto)
  - `desk-executor`: Nemotron 3.5 Lightning Free (constrained to `python -m desk submit`)
- `desk/risk.py` enforces 5x leverage, 10% of equity as margin, 4 positions and 2.5% risk per trade. Margin is split across 4 slots and the stop must stay inside the liquidation distance.
- `desk/orchestrator.py` runs the pipeline; `desk/ft_api.py` wraps `FtRestClient`; `desk/market.py` reads the 1m archive; `desk/agent_runner.py` invokes `opencode run --agent ... --format json` (Windows `.cmd` aware); `desk/journal.py` writes the JSONL decision journal.
- CLI: `python -m desk {ping,scan,review,submit,journal,status}`.
- Tests: 10 passed in `tests/desk`.
- Verified: `desk ping` -> pong; `desk scan` ran the scout end to end; `desk submit --dry-run` sized 250 USDC margin at 5x (25 USDC risk) on 10k equity.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`
- `.\venv\Scripts\python.exe -m desk ping`
- `.\venv\Scripts\python.exe -m desk scan`
- `.\venv\Scripts\python.exe -m desk submit --pair BTC/USDC:USDC --side long --stop 0.02 --leverage 5 --dry-run`

**Files:** `desk/*.py`, `.opencode/agents/desk-*.md`, `tests/desk/*.py`, `CHANGELOG.md`, `STARTUP.md`

## 2026-12-12 - DeskStrategy and Hyperliquid 1m candle archive

**Project:** `freqtrade`
**When:** 2026-12-12 19:12 PST
**Summary:** Added the minimal DeskStrategy (no signal entries or exits, 5x leverage cap) and a Hyperliquid 1-minute candle archive that mirrors the parquet archive pattern from the other Hyperliquid bot.

**Details:**
- `user_data/strategies/DeskStrategy.py`: interface v3, shorting enabled, 5m timeframe, no entry/exit signals (the external brain forces trades through REST), a -10% guard stoploss, ROI effectively disabled, limit entry/exit orders, and a `leverage()` callback capped at 5x. Verified with `freqtrade list-strategies` -> OK.
- `scripts/hl_1m_archive.py`: pulls the latest ~5000 1-minute bars per whitelist coin from the Hyperliquid candleSnapshot API, merges and dedupes into `user_data/data/archive/hyperliquid/1m/{COIN}.parquet`, writes `_manifest.json` and `_archive.log`, records permanent gaps, retries 429s, and supports `--self-test` and `--dry-run`.
- `scripts/hl_1m_archive.ps1` launcher and `scripts/install_hl_1m_archive_task.ps1` (task `Desk_HL_1m_Archive`, default daily at 04:20). The scheduled task has NOT been installed yet.
- Seeded archive: BTC, ETH and SOL with 5000 bars each, 2026-12-09 15:53 UTC to 2026-12-13 03:12 UTC.
- `env/.env` is gitignored through the `env/` rule in `.gitignore`. It holds `HYPERLIQUID_PRIVATE_KEY` and `HYPERLIQUID_ADDRESS`; Freqtrade expects `FREQTRADE__EXCHANGE__PRIVATEKEY` and `FREQTRADE__EXCHANGE__WALLETADDRESS`, so a start wrapper will map them when live keys are needed. Dry-run does not need keys.

**Verify / operate:**
- `.\venv\Scripts\freqtrade.exe list-strategies -c user_data/config.json`
- `.\venv\Scripts\python.exe scripts\hl_1m_archive.py --self-test`
- `.\venv\Scripts\python.exe scripts\hl_1m_archive.py`

**Files:** `user_data/strategies/DeskStrategy.py`, `scripts/hl_1m_archive.py`, `scripts/hl_1m_archive.ps1`, `scripts/install_hl_1m_archive_task.ps1`, `CHANGELOG.md`, `STARTUP.md`

## 2026-12-12 - Hyperliquid futures dry-run config created

**Project:** `freqtrade`
**When:** 2026-12-12 18:54 PST
**Summary:** Added `user_data/config.json` for Hyperliquid USDC-margined perpetual futures in dry-run, with 4 max open trades, a 10% tradable balance ratio, isolated margin, REST API on localhost, and a BTC/ETH/SOL whitelist.

**Details:**
- `trading_mode: futures`, `margin_mode: isolated`, `stake_currency: USDC`, `dry_run: true`, `dry_run_wallet: 10000`.
- `tradable_balance_ratio: 0.1` with `max_open_trades: 4` and `stake_amount: unlimited` gives 2.5% of equity as margin per position when all slots are in use, with total margin capped at 10%.
- `fee: 0.00045` (taker) for conservative backtests; Hyperliquid maker is 0.00015.
- API server on `127.0.0.1:8080` so the external brain can drive the bot over REST. Local dev credentials are stored in the gitignored `user_data/config.json`.
- Exchange keys are intentionally absent (dry-run only). Live keys must come from `FREQTRADE__EXCHANGE__WALLETADDRESS` and `FREQTRADE__EXCHANGE__PRIVATEKEY` environment variables.
- Validated with `freqtrade show-config` and `freqtrade test-pairlist`; BTC/ETH/SOL perps confirmed on Hyperliquid.
- Known constraint: Hyperliquid only serves about 5000 historic candles and Freqtrade cannot download older Hyperliquid history, so the backtesting data strategy is still open.

**Verify / operate:**
- `.\venv\Scripts\freqtrade.exe test-pairlist -c user_data/config.json`

**Files:** `user_data/config.json` (gitignored), `CHANGELOG.md`, `STARTUP.md`

## 2026-12-12 - Risk envelope finalized (5x leverage, 10% equity margin)

**Project:** `freqtrade`
**When:** 2026-12-12 18:51 PST
**Summary:** Finalized the desk risk limits: max 5x leverage per position and max 10% of equity committed as margin in total, with max 4 concurrent positions and 2.5% max risk per trade.

**Details:**
- Max leverage per position: 5x.
- Max total margin: 10% of account equity across all open positions.
- Max concurrent positions: 4.
- Max risk per trade: 2.5% of equity.
- Implied caps: at most 50% of equity in notional exposure (10% margin x 5x); with 4 positions the average margin budget is 2.5% of equity per position.
- Fees and funding stay in backtests: Hyperliquid 0.015% maker, 0.045% taker.

**Verify / operate:**
- The external brain enforces these limits before every order; the Freqtrade config also caps leverage and stake so both layers agree.

**Files:** `CHANGELOG.md`, `STARTUP.md`

## 2026-12-12 - Venv initialized and AI desk decisions recorded

**Project:** `freqtrade`
**When:** 2026-12-12 18:45 PST
**Summary:** Created the Python 3.12.10 virtual environment, installed Freqtrade in editable mode plus dev requirements, and verified the install with a smoke test. Recorded the agreed architecture for the AI-assisted crypto perpetuals trading desk being built on this repo.

**Details:**
- `python -m venv venv` using Python 3.12.10 (`venv\` is gitignored).
- `pip install -e .` installed freqtrade 2026.11-dev-a6456ff8d with ccxt 4.5.96, pandas 3.1.1, ta-lib 0.8.3.
- `pip install -r requirements-dev.txt` installed pytest and other dev tooling.
- Smoke test: `pytest tests/test_misc.py -q` -> 42 passed.
- Desk architecture decisions:
  - Exchange: Hyperliquid perpetual futures (operator holds the API key; secrets go in environment variables, never in the repo).
  - Every trade is gated by the agent committee (agree or veto) before execution.
  - The decision brain is external to the bot and drives Freqtrade through its REST API.
  - Risk envelope: leverage cap 10 (unit to confirm: 10x leverage vs 10% margin), max 4 concurrent positions, max 2.5% risk per trade.
  - Backtests must include fees and funding. Hyperliquid fees: 0.015% maker, 0.045% taker.
  - Agent roster includes a news and social sentiment analyst feeding the committee.

**Verify / operate:**
- `.\venv\Scripts\freqtrade.exe --version`
- `.\venv\Scripts\python.exe -m pytest tests/test_misc.py -q`

**Files:** `venv/` (local, gitignored), `CHANGELOG.md`, `STARTUP.md`
