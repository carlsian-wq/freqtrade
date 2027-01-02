# Changelog

## 2027-01-01 - Manual desk cycle setup headers show pair and side

**Project:** `freqtrade`
**When:** 2027-01-01 18:30 PST
**Summary:** Fixed the manual `desk cycle` ending output so every `--- setup N of N ---` block starts with the asset pair and traded direction instead of `?  ?`, and pre-entry guard drops no longer print `DROPPED at backtest` when the backtest never ran.

**Details:**
- Root cause: `Orchestrator.review()` early-return veto dicts (already-open, stale snapshot, side slots full, entry-zone/stop/target guards, backtest drops, backtester/sentiment/committee failures) carried no `pair` or `side`, and post-technician guards/backtest drops carried no `technician`; `format_brief()` fell back to `?  ?`. `format_brief()` also labeled every `drop_reason` as `DROPPED at backtest` even for `stage="pre_entry"` guards (for example the first-target-under-1R and stop-under-0.25-ATR drops).
- `desk/orchestrator.py`: every `review()` return now includes `pair` and the traded `side` (the faded side after a fade), and post-technician returns include `technician` plus the collected `backtest`/`sentiment`/`market` fields where reached. This keeps the in-memory review used by `desk cycle` consistent with the journal and dashboard cards.
- `desk/report.py`: `format_brief()` prefers `review["pair"]`/`review["side"]` with the technician fields as fallback; a pre-entry `drop_reason` now renders as `Decision: SKIPPED at pre-entry - <reason>` (matching the journal/dashboard card) while backtester drops keep `Decision: DROPPED at backtest (...)`. Pre-entry skips also omit the empty `Backtest: not run` line.
- Tests: added `test_format_brief_pre_entry_drop_shows_pair_side_and_stage`, `test_format_brief_backtest_drop_shows_pair_side`, and `test_cycle_pre_entry_drop_result_carries_pair_and_side`, plus identity assertions on the existing guard/error review tests. `pytest tests/desk -q`: 301 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 301 passed.
- Run `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh`; each `--- setup N of N ---` block now begins with `<PAIR>  <LONG|SHORT>` (for example `DOGE/USDC:USDC  LONG`), and pre-entry guard drops read `Decision: SKIPPED at pre-entry - ...`.
- No bot restart and no journal rules bump; the next manual or scheduled cycle loads the changed report code in a fresh process.

**Files:** `desk/orchestrator.py`, `desk/report.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_report.py`, `CHANGELOG.md`

## 2027-01-01 - Journal v10 epoch rollover after technician/backtester contract fix

**Project:** `freqtrade`
**When:** 2027-01-01 17:28 PST
**Summary:** Bumped the decision journal rules version from v9 to v10 for the 2027-01-01 technician/backtester contract fix, rotated all v9 rows into the archive, archived the Epoch 001 v9 card, and opened Epoch 001 v10 with the trade-count reset. Updated the operator docs, trade-analysis skill notes, and journal tests to match.

**Details:**
- `desk/journal.py`: `CURRENT_RULES_VERSION = 10` and a new `RULES_VERSION_NOTES[10]` entry (technician first target >= 1R from the entry-zone midpoint with no repo/code tools; fail-closed 25-key backtester output contract).
- Journal rotation (`python -m desk journal rotate --reason rules`, run after the scheduled 17:10 PST NVIDIA cycle released `cycle.lock`): archived 1,960 v9 rows covering 2026-12-30..2027-01-01 (UTC `2026-12-31T02:01:14Z`..`2027-01-02T01:25:36Z`) to `user_data/desk/archive/journal_0009_v9_20261230-20270101.jsonl` (2,054,528 bytes); active `user_data/desk/journal.jsonl` is empty (0 lines) ready for v10 rows. `python -m desk journal check --include-archive`: OK.
- Epoch cards: archived `user_data/desk/epochs/epoch-001.md` -> `user_data/desk/epochs/archive/epoch-001-v9.md` with the v9 sample summary (n = 11 valid closed round trips #74-#84: net +84.56 USDC, PF 5.159, win rate 81.8%, avg net R +0.442R, max drawdown 1.460R; no v9-origin trades were open at rotation), and wrote the new Epoch 001 v10 card (opened 2027-01-01 PST, count reset n = 0, same fixed thresholds, 100-trade or 6-week review).
- Docs: updated the rules-version and epoch-card references in `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, and `.opencode/skills/desk-trade-analysis/SKILL.md`.
- Tests: `tests/desk/test_journal.py` now asserts `CURRENT_RULES_VERSION == 10` and includes `test_rules_rotation_to_v10_archives_v9_rows_and_keeps_v10`. `pytest tests/desk -q`: 298 passed.
- Handoff archive: refreshed `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place (71 entries, `desk-handoff/` layout) from the working tree, excluding secrets, journals, archives and trade DBs.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> `Journal check: OK`; active 0 lines, v9 archive listed.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 298 passed.
- `user_data\desk\epochs\epoch-001.md` is Epoch 001 v10; superseded card is `user_data\desk\epochs\archive\epoch-001-v9.md`.
- Next scheduled desk cycle writes `rules_version: 10` rows to the active journal.

**Files:** `desk/journal.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`

## 2027-01-01 - Technician >=1R first-target prompt and fail-closed backtester output contract

**Project:** `freqtrade`
**When:** 2027-01-01 17:10 PST
**Summary:** Patched `.opencode/agents/desk-technician.md` so `targets[0]` must pay at least 1R from the entry-zone midpoint and the model must reject sub-1R setups with `valid: false`, and forbade repository/code tools in that prompt. Patched `.opencode/agents/desk-backtester.md` to require the full 25-key `desk backtest` JSON verbatim, and added `Orchestrator.backtest_contract_problem()` so a trimmed or mismatched backtester reply fails closed at the `backtester` stage instead of reaching committee or `trade_context`.

**Details:**
- Trigger: the 2027-01-01 Google profile cycle (`900c1ed6fc55`) had 4/6 technicians fade into `skipped/target_too_close` (first target under 1R in the traded direction) and 2/6 backtester replies dropped 9 metadata fields (16-key trimmed output) while passing the metric gates; the NVIDIA baseline had 147/147 full 25-key replies. A Google technician also made 4 extra `glob`/`grep` repository calls before the prompt fix.
- Technician prompt: added the first-target rule (`targets[0]` distance from the entry-zone midpoint >= `stop_distance` x midpoint, with long/short examples), noted that fade mirrors only `targets[0]` so a sub-1R first target is rejected even when a later target is further, and required `valid: false` when no realistic 1R target exists. Added a no-repo/no-code rule (`never use glob, grep, read, shell or execute`).
- Backtester prompt: kept the no-probe rule, now explicitly forbidding `read`/`glob`/`grep` repository inspection. Replaced the truncated 16-key example with the full 25-key shape, its explicit key list, and nested `basket`/`trades_per_pair`/`primary`/`walk_forward`/`monte_carlo` fields. Documents the zero-trade/too-few-trade exception: `trades_per_pair`, `primary_share` and `primary` may be omitted and `monte_carlo` may contain only `iterations` and `verdict`.
- Orchestrator: new constants `BACKTEST_ALWAYS_KEYS` (22), `BACKTEST_TRADE_KEYS` (3), `BACKTEST_REQUIRED_KEYS` (25), and numeric/string/nested key tuples. `Orchestrator.backtest_contract_problem()` validates required keys (the 3 trade keys only when `trades > 0`), `pair`/`side` identity against the requested setup, non-empty string fields, numeric metric types, boolean `low_sample`, basket list including the pair, per-pair counts, `primary` fields, `walk_forward` keys/windows/numbers, and `monte_carlo` keys/blocks/numbers. Wired into `review()` right after the backtester error response and before the low-sample/metric gates; a failure journals `stage="backtest"`, `status="error"` with the problem and raw backtest and returns a `backtester`-stage veto.
- Tests: `tests/desk/test_orchestrator.py` adds `_backtest_contract()` and `_contract_from_prompt()` helpers, updates stub fixtures to the 25-key shape, and covers trimmed-output rejection, wrong identity/nested shape rejection, zero-trade/too-few-trade acceptance, prompt contract regression, and fail-closed missing PF/Sharpe metric gate. `pytest tests/desk -q`: 298 passed.
- Docs: updated `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`) and `STARTUP.md` for the technician first-target/no-repo rules and the backtester 25-key contract validation and error path.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 298 passed.
- Google validation rerun (profile applied with `desk agent-check --google --apply`; cycle `d31b248f6428`, `2027-01-02T00:57:32Z`-`01:05:45Z`, 494.7s including a 91s refresh and 5 backtests; 18 requests, 0 retries/errors): TRUMP skipped `stale_snapshot`; APT/DOGE/TAO/WLD/UNI technicians all valid with first-target R 1.001-1.184 and zero tool calls (no glob/grep); 5/5 backtests returned the full 25-key shape with matching pair/side and no contract errors; DOGE/TAO/WLD/UNI vetoed by the PF/Sharpe/Monte Carlo gates; APT advanced through sentiment/committee and was vetoed by committee (prob_ruin 59.45%, negative sentiment); 0 agreed/submitted. Live agent files restored with `desk agent-check --nvidia --apply`.
- A trimmed reply now shows a journal row `stage="backtest"`, `status="error"` with `"backtest output missing fields: ..."` and a backtester-stage veto (none occurred in the rerun).

**Files:** `.opencode/agents/desk-technician.md`, `.opencode/agents/desk-backtester.md`, `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `CHANGELOG.md`

## 2027-01-01 - agent-check --google profile assigned from Google free-tier limits

**Project:** `freqtrade`
**When:** 2027-01-01 15:42 PST
**Summary:** Added `desk agent-check --google`, assigning every desk agent a Google free-tier Flash-Lite model sized against the attached Google rate-limit table and the measured per-cycle request rates. The profile splits load across the two 500 RPD Flash-Lite models; live `.opencode/agents/desk-*.md` files stay on the current NVIDIA assignments until `--google --apply` is run.

**Details:**
- Measured desk demand from the 2027-01-01 cycle sample: ~14.07 model requests/cycle, ~30 completed cycles/day -> ~422 desk calls/day, plus the scheduled pre-cycle `agent-check` probes once per distinct current model per cycle (~30 probes/day/model). Mean cycle 11.74 min.
- Assignments in `PROFILES["google"]`: `desk-scout` and `desk-backtester` -> `google/gemini-3.1-flash-lite`; `desk-technician`, `desk-sentiment`, `desk-committee` and `desk-executor` -> `google/gemini-3.5-flash-lite#high`. Both Flash-Lite models are 15 RPM / 250K TPM / 500 RPD in the CSV.
- Load check: 3.5 Flash-Lite ~225 RPD (169 technician + 13 sentiment + 13 committee + 0 executor + 30 probes = 45% of 500); 3.1 Flash-Lite ~257 RPD (38 scout + 189 backtester + 30 probes = 51%). Peak observed bursts are <=6 requests/min and well under 15 RPM; prompts stay well under 250K TPM.
- Rejected from primary: Gemini 3.8 / 3.6 / 3 Flash, Gemini 4 Hydrogen, Gemini Helium and Gemini 2.5 Flash Lite are 5-10 RPM / 20 RPD, and the 30/day probes alone would exhaust them (also below technician/backtester daily volume). Gemma 4 26B has 30 RPM / 14,400 RPD but only 16K TPM: scout inputs are ~13.9K tokens, sentiment ~14.9K, committee up to 16.4K and backtester tool loops up to ~32K; Gemma tool support is not used by the desk and it showed 120-360s reasoning turns on technician/committee. Gemma 4 31B also timed out at 120s previously. Gemini 4 Neon, 4 Carbon, 3.1 Pro and Deep Research rows have 0 free-tier RPM/TPM/RPD.
- Verified in the Google provider connection: `google/gemini-3.5-flash-lite#high` probe ok 4.3s, `google/gemini-3.1-flash-lite` ok 1.1s, `google/gemma-4-26b-a4b-it` ok 1.4s; both Flash-Lite models also completed a shell-tool + JSON smoke call (3.1 in 2.1s, 3.5 in 5.1s).
- `desk agent-check --google` dry run reports 6 changes and does not write; `--google` joins the mutually exclusive `--subscribed/--openfree/--nvidia/--mixmodel` group. `--apply` would write the six agent files and journal the profile.
- Docs updated: `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`. Tests: 294 passed in `pytest tests/desk -q`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --google` -> 6 changed dry run with the assignments above.
- `.\venv\Scripts\python.exe -m desk agent-check --google --apply` switches the live agents to Google; `--nvidia --apply` switches back.
- After applying, the next cycles' journal rows and OpenCode sessions should show `google/gemini-3.1-flash-lite` (scout/backtester) and `google/gemini-3.5-flash-lite#high` (technician/sentiment/committee/executor).

**Files:** `desk/agent_health.py`, `desk/__main__.py`, `tests/desk/test_agent_health.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `CHANGELOG.md`

## 2027-01-01 - desk-trade-analysis skill always ends reviews with a Recommendation summary

**Project:** `freqtrade`
**When:** 2027-01-01 14:21 PST
**Summary:** Updated the `.opencode/skills/desk-trade-analysis/SKILL.md` Output section so every closed-trade review response ends with a final `Recommendation:` summary line, even when the recommendation is only "no change after Trade #NN analysis". Applies to the `desk-trades` command and any session following the skill; report-only behavior is unchanged.

**Details:**
- The Output section previously ended at the epoch record and put per-anomaly "recommend - do not apply" guidance inside the anomaly pass, with no single closing recommendation summary.
- Added an explicit final-line requirement after the epoch record: `Recommendation: ...` states whether any knob, config, strategy or process change is recommended, and never applies a change. Example: `Recommendation: no change after Trade #83 analysis`.
- No code, config, strategy, journal, state or bot-restart changes; the skill remains report-only and its memory MCP `remember` write remains the only write it performs.

**Verify / operate:**
- Run the `desk-trades` command (or load `desk-trade-analysis`) on the next closed trade; the report should end with the epoch record followed by `Recommendation: ...`.
- Confirm `.opencode/skills/desk-trade-analysis/SKILL.md` Output section includes the "Always end the response with a final `Recommendation:` summary line" rule.

**Files:** `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`

## 2026-12-30 - NVIDIA NIM nemotron-3.5-super-vl outage was transient; restored to technician and committee

**Project:** `freqtrade`
**When:** 2026-12-30 18:10 PST
**Summary:** The 21:01 UTC scheduled `agent_health` check swapped `desk-committee` and `desk-technician` from `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` to `google/gemini-3.5-flash-lite#high` after NVIDIA NIM returned `Specified function ... is not found` twice for that model. Three fresh probes at 02:06-02:10 UTC all returned `ok` (1.8-3.6s), the model is back in the NIM `/v1/models` catalog, and a direct chat completion returned HTTP 200, so the outage was temporary. Restored the two agent files with `desk agent-check --nvidia --apply`; no replacement NVIDIA model was needed.

**Details:**
- Failure window: the last successful super-vl calls were the 20:16/20:19 UTC technician/committee (journal_0007 v7); the 21:01:26 UTC `agent_health` row recorded two failed probes for `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` with `Function id 'b300b2c8-f52e-40c2-aa0c-6a55fd5e50e1' version 'null': Specified function in account '...' is not found`. Other NVIDIA models (laguna, lightning, nano-omni) probed `ok` at the same time, so the outage was model-specific on the NIM side.
- The `--nvidia` profile map in `desk/agent_health.py` never changed (still nemotron for technician/committee); the swap rewrote `.opencode/agents/desk-technician.md` and `.opencode/agents/desk-committee.md` because `AgentHealth` probes each agent's current model and replaces an offline one with the first online roster preference (Gemini Flash-Lite).
- Recheck at 2026-12-30 18:08 PST: `probe_model('nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b')` 3/3 `ok` (1.8s, 1.9s, 3.6s); `GET /v1/models` lists the model; direct `/v1/chat/completions` returned HTTP 200 (reasoning tokens consumed the 16-token cap so content was empty).
- `desk agent-check --nvidia --apply`: 2 changed (`desk-committee`, `desk-technician` -> `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b`), journaled as `agent_health` profile nvidia. Follow-up `desk agent-check`: 6 checked, 0 swapped, 0 offline. The 02:10 UTC scheduled cycle then started with the restored models.
- Docs: `FT-OPERATIONS.md` roster table refreshed to the live `--nvidia` assignments and `--nvidia`/`--mixmodel` lineup wording clarified; `FT-OPERATIONS.html` rebuilt; `STARTUP.md` model table updated; handoff zip rebuilt.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` -> 6 checked, 0 swapped, 0 offline.
- Next technician/committee journal rows should show `model: nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b`.
- If NIM fails this model hard again, agent-check auto-swaps the two roles to Gemini Flash-Lite until restored; run `desk agent-check --nvidia --apply` once the model answers again.

**Files:** `.opencode/agents/desk-technician.md`, `.opencode/agents/desk-committee.md`, `desk/agent_health.py` (unchanged, profile confirmed), `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-30 - Freshness guard closes UNI #68 stale-snapshot gap (journal v9; live mark beside fill open_rate)

**Project:** `freqtrade`
**When:** 2026-12-30 17:55 PST
**Summary:** The UNI #68 post-mortem showed a 9.3-minute-old 1m snapshot (mark 4.9000) slipping under the old 10-minute limit while the fill was 4.9497, 1.01% above the planned zone. Snapshot age is now measured from the last closed 1m bar (`open_time + 1m`), the default `max_snapshot_age_min` is lowered from 10 to 2 minutes, each coin is refreshed once per stale check before technician, after technician and before execute (and rejected fail-closed if still stale), and `trade_context` records the fill `open_rate` beside the live pre-execute `mark` (the execute row already keeps the live `market` beside the fill `result`). Journal rules bumped to v9, v8 rows and the Epoch 001 v8 card archived, and Epoch 001 v9 opened with a reset count.

**Details:**
- Root cause (#68, cycle `eafd9db32238`): cycle refresh ran 22:12:02 UTC with last stored bar 22:10 (close 4.9000); the 22:11 bar spiked high 4.9657 / close 4.9463, but technician/committee/pre-execute guard all used mark 4.9000 with `archive_age_min` 9.3. `max_snapshot_age_min=10.0` let it pass without a refresh and the fill was 4.9497 vs zone [4.85, 4.90].
- `desk/market.py`: new `archive_age_min(last_open, now=None)` returns minutes since the last stored 1m bar closed (`open_time + 1 minute`, UTC, floored at 0); `snapshot()` uses it so a freshly refreshed archive (which drops the forming minute) is ~0-1 minute old rather than crossing the 2-minute limit at a minute boundary.
- `desk/config.py`: `max_snapshot_age_min` default and `DESK_MAX_SNAPSHOT_AGE_MIN` fallback lowered from 10.0 to 2.0. Existing `_fresh_snapshot()` path in `desk/orchestrator.py` refreshes the coin once via `refresh_archive([pair], cycle_id)` on any `snapshot_problem()`, re-reads, and fails closed before technician, after technician, and immediately before `forceenter`; blocks journal `skipped/stale_snapshot` (review) or `risk/blocked` with `guard_status` and `check: before_execute` (execute). No live-ticker source was added: bot `pair_candles` was stale/empty during probing, so the 1m archive refresh remains the reliable path.
- `desk/orchestrator.py`: `journal_trade_context()` validates and records `open_rate` from the fill result beside live `mark`, `archive_age_min`, `entry_zone`, and `zone_drift`; `execute()` already writes live `market` next to fill `result`.
- `desk/journal.py`: `CURRENT_RULES_VERSION = 9` with a v9 note. Tests updated/added: `tests/desk/test_market.py` (bar-close age: UNI #68 22:10 bar at 22:19:18 is 8.3m, fresh at 22:11:10 is 10s, never negative), `tests/desk/test_orchestrator.py` (2.0 default config + cycle/start, 9.3m UNI #68 snapshot triggers one refresh and veto under 2m, stale payload limit 2.0, committee prompt max 2m, trade_context/execute record live mark + fill `open_rate`), `tests/desk/test_journal.py` (v9 append/rotation), `tests/desk/test_report.py` (stale example 2m). `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 293 passed.
- Journal rotation at 2026-12-30 17:53 PST archived 153 v8 rows to `user_data\desk\archive\journal_0008_v8_20261230-20261230.jsonl` (157,856 bytes, sha256 `1DEB2BE5FDF4556F8EBA09D223B0FA6EE126C5B0F3EAEEBDA7E7B882E7633C5B`); active journal is 0 lines and the next cycle writes v9 rows. `journal check --include-archive`: OK, 8,767 lines total (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846; v7 623; v8 153).
- Epoch 001 v8 card archived to `user_data\desk\epochs\archive\epoch-001-v8.md`: v8 sample closed at n=3 (#69-#71), net -65.89 USDC, PF 0.000, win rate 0.0%, avg net R -1.061R, max DD 3.184R; #72 (ETH short) and #73 (ENA short) opened under v8 and were still open at rotation, so they are v8-origin and excluded from v9. New `user_data\desk\epochs\epoch-001.md` is Epoch 001 v9 (opened 2026-12-30 PST, count reset n=0, same fixed PF/expectancy thresholds).
- Docs updated: `STARTUP.md`, `FT-OPERATIONS.md` (+ rebuilt `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`; handoff zip rebuilt in place.
- No bot restart needed: the guard runs in the external desk brain (`python -m desk ...`) which reloads code each cycle; the running dry-run Freqtrade bot on port 8080 was not restarted. Open v8 trades #72/#73 keep the v8 funding-aware BE lock (already loaded).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 293 passed.
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK (8,767 lines; 8 archives; active 0).
- Next desk cycle/start shows `max_snapshot_age_min: 2.0` and writes `rules_version: 9`; stale snapshots journal `skipped/stale_snapshot` (review) or `risk/blocked` (execute) after one per-coin refresh; execute/trade_context rows carry live `mark` and fill `open_rate`.
- Open handoff zip and verify all 71 entries match the working tree; zip `testzip()` passes.

**Files:** `desk/market.py`, `desk/config.py`, `desk/orchestrator.py`, `desk/journal.py`, `tests/desk/test_market.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_journal.py`, `tests/desk/test_report.py`, `STARTUP.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data\desk\epochs\epoch-001.md` (gitignored), `user_data\desk\epochs\archive\epoch-001-v8.md` (gitignored), `user_data\desk\archive\journal_0008_v8_20261230-20261230.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-30 - Funding-aware BE lock follow-up: verified progressive tightening, 0.5R cap and funding in every stop record

**Project:** `freqtrade`
**When:** 2026-12-30 15:06 PST
**Summary:** The parallel desk recommended two funding-aware BE lock properties: keep tightening the stop on each update as funding accrues without ever sitting more than 0.5R past entry, and save how much funding the position had paid on every breakeven stop record. Both were already part of the v8 implementation; added explicit regression tests for progressive tightening, the 0.5R cap, and `funding_fees` on `be_lock` stop events, and clarified the docs. No trading-behavior change, so the restarted engine needs no further reload.

**Details:**
- `user_data/strategies/DeskStrategy.py`: `be_lock_price()` already recomputes `-funding_fees / amount` on every `managed_stop_price()` call (tightening short stops lower and long stops higher as funding cost accumulates) and caps the total distance at `(be_lock_r * stop - 1e-5) * entry`, 0.5R past entry. `log_stop_event()` already writes `funding_fees` on every stop row. Only docstrings were clarified.
- `tests/desk/test_strategy.py`: added `test_be_lock_tightens_as_funding_builds_and_caps_at_half_r` (funding cost 0 -> 200 USDC, stop ratchets from 99.76 down to the 99.001 cap) and `test_be_lock_event_records_funding_paid_and_tighter_stop` (two `be_lock` rows with `funding_fees` 0.0 then -10.0 and the stop tightening by 0.10). Full suite: `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 290 passed.
- Live confirmation: UNI #68 armed its `be_lock` at 22:58:06 UTC after the restart; the recorded row has `stop: 4.93782072`, `prev_stop: 5.09175639`, `event: "be_lock"`, `funding_fees: 0.0`.
- Docs clarified with the tightening/cap and per-record `funding_fees` wording: `STARTUP.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`. Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place and verified all 71 entries.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 290 passed.
- Check a v8 `be_lock` row in `user_data\desk\stop_events.jsonl` has a `funding_fees` value; as funding accrues the `stop` should tighten toward but never beyond 0.5R past entry.

**Files:** `tests/desk/test_strategy.py`, `user_data\strategies\DeskStrategy.py` (gitignored, docstrings), `STARTUP.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-30 - Funding-aware BE lock (journal v8) closes SUPER #65 negative fee_be_lock exit

**Project:** `freqtrade`
**When:** 2026-12-30 14:44 PST
**Summary:** Trade #65 (SUPER/USDC:USDC short) armed its 0.5R `fee_be_lock` at 0.10095712 but closed at 0.10099 for -1.8230 USDC because 8.5 hours of funding cost -2.6966 USDC exceeded the fee+slippage cushion. `DeskStrategy.be_lock_price()` now adds accrued funding cost per unit to the lock distance, journal rules bumped to v8, v7 journal rows and the v7 epoch card archived, and Epoch 001 v8 opened with a reset count.

**Details:**
- Trade #65 (cycle `5a8a1956bde3`, fd=1) opened 2026-12-30 13:30:15 UTC at 0.1012 for 7,340 SUPER (3x, tag `sl=0.0570`). Peak was 0.5636R (min_rate 0.097949), never reaching the 0.7R trail; `be_lock` armed at 21:12:05 UTC at 0.10095712 = entry * (1 - (0.09% round-trip fee + 0.15% cushion)). At that moment accrued funding was already about -2.53 USDC; by close funding_fees was -2.6966045213813823 USDC across nine hourly negative-rate settlements (the short paid). The stop triggered 22:38:47 UTC at requested 0.10095, filled 0.10099 (0.0396% stop overshoot, inside the 0.15% cushion), and closed for -1.82303809 USDC (-0.0431 net R, +0.0364 gross R). At the old stop price 0.10095 the net after fees and funding would have been about -1.53 USDC; the cushion covered stop slippage but not funding.
- `user_data/strategies/DeskStrategy.py`: added `funding_distance(trade)` returning `-funding_fees / amount` only when cumulative `funding_fees` is negative (a cost) and amount > 0; a funding rebate never loosens the lock. `be_lock_price(entry, stop, is_short, funding_per_unit)` adds that price distance to `(round_trip_fee + be_slippage_buffer) * entry` and caps the total distance at `(be_lock_r * stop - 1e-5) * entry`; `managed_stop_price()` passes it for both sides. On #65 the funding-aware lock would have been 0.10061250 at arm time (funding -2.5295) and 0.10058974 at the final -2.6966 funding, keeping about +1.11 USDC (the 0.15% cushion) at the stop before slippage instead of -1.53. New `stop_events.jsonl` rows also record `funding_fees`.
- `desk/journal.py`: `CURRENT_RULES_VERSION = 8` with a v8 note. Tests updated/added in `tests/desk/test_strategy.py` (SUPER #65 short regression, long funding cost, funding rebate ignored, funding capped inside 0.5R) and `tests/desk/test_journal.py` (v8 append/rotation). `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 288 passed.
- Journal rotation at 2026-12-30 14:43 PST archived 623 v7 rows (2026-12-29..2026-12-30 Pacific) to `user_data/desk/archive/journal_0007_v7_20261229-20261230.jsonl` (669,322 bytes, sha256 `9e6d9a1337b596f6266b452c5a2dd0b1ff8b16c3eb3cf1420bd87bd6849a985f`); active journal is 0 lines and the next cycle writes v8 rows. `journal check --include-archive` OK: 8,614 lines total (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846; v7 623).
- Epoch 001 v7 card archived to `user_data/desk/epochs/archive/epoch-001-v7.md`: v7 sample closed at n = 7 (trades #61-#67), net -6.05 USDC, PF 0.620, win rate 57.1% (4/7), avg net R -0.079R, max drawdown 1.394R; UNI #68 opened under v7 and was still open at rotation. New `user_data/desk/epochs/epoch-001.md` is Epoch 001 v8 (opened 2026-12-30 PST, count reset n=0, same fixed PF/expectancy thresholds).
- Docs updated: `STARTUP.md`, `FT-OPERATIONS.md` (+ `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, and `.opencode/skills/desk-trade-analysis/SKILL.md` (v8 version notes, funding-aware lock formula, red flag). Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place (same `desk-handoff/` layout, 71 entries, every entry refreshed from the working tree, no secrets/journal/archive/trade DB).
- The running `freqtrade.exe trade ... --strategy DeskStrategy` bot (port 8080) was not restarted; trade #65 closed at 22:38:47 UTC before this change. Restart it to load the v8 strategy before the next 0.5R BE lock arms; open UNI #68 had peak ~0.46R at check, so its initial stop is unchanged on restart.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 288 passed.
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK (8,614 lines; 7 archives).
- `.\venv\Scripts\python.exe -m desk journal rotate --reason rules --dry-run` -> "No rotation: journal is empty".
- Restart the desk bot (`.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy`) to load `funding_distance()` and the funding-aware `be_lock_price()`. New v8 `be_lock` stops include accrued funding; new `user_data\desk\stop_events.jsonl` rows record `funding_fees`. Open `http://localhost:8510`; closed trade #65 should show exit reason "BE lock (trailing_stop_loss)" and -1.82 USDC.
- Open the handoff zip and verify all 71 entries match the working tree; zip `testzip()` passes.

**Files:** `user_data\strategies\DeskStrategy.py` (gitignored), `desk/journal.py`, `tests/desk/test_strategy.py`, `tests/desk/test_journal.py`, `STARTUP.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data\desk\epochs\epoch-001.md` (gitignored), `user_data\desk\epochs\archive\epoch-001-v7.md` (gitignored), `user_data\desk\archive\journal_0007_v7_20261229-20261230.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-29 - BE lock slippage cushion widened to 0.15%, journal v7 and Epoch 001 v7

**Project:** `freqtrade`
**When:** 2026-12-29 20:28 PST
**Summary:** Following the HYPE #60 review, widened `DeskStrategy.be_slippage_buffer` from 0.05% (`0.0005`) to 0.15% (`0.0015`), bumped journal rules to v7, archived all 846 v6 journal rows into `journal_0006_v6_20261228-20261229.jsonl`, archived the Epoch 001 v6 card, opened Epoch 001 v7 with a reset count, and rebuilt the handoff zip.

**Details:**
- HYPE #60 (v6, cycle `2403ff7e31c9`, fd=1) armed its 0.5R BE lock at 65.1050196 (entry 65.014 x 1.0014 = 0.09% fees + 0.05% cushion) and the stop-market exit filled 65.057, 0.0738% through the lock, for net -0.1666 USDC. The 0.15% cushion makes the v7 lock `entry * (1 +/- 0.0024)` (0.09% fees + 0.15% cushion), so the same 0.0738% overshoot stays above fee parity; the 0.5R excursion cap (`be_lock_r * stop - 1e-5`) is unchanged.
- `desk/journal.py`: `CURRENT_RULES_VERSION = 7` with a v7 note (BE lock cushion 0.05% -> 0.15%, HYPE #60 follow-up). Tests updated for the new lock price and v7 rotation; added a HYPE #60 overshoot regression test. `pytest tests/desk -q` -> 284 passed.
- Journal rotation at 2026-12-29 20:27 PST archived 846 v6 rows (2026-12-28..2026-12-29 Pacific) to `user_data/desk/archive/journal_0006_v6_20261228-20261229.jsonl` (1,020,423 bytes, sha256 `88538e4bad49d4b81efd84e0c5bd701790dcd7167588bc80bf8b80490d887721`); active journal is 0 lines and the next cycle writes v7 rows. `journal check --include-archive` OK: 7,991 lines total (v1 3,253; v2 1,244; v3 1,514; v4 25; v5 1,109; v6 846).
- Epoch 001 v6 card archived to `user_data/desk/epochs/archive/epoch-001-v6.md` with status ARCHIVED; new `user_data/desk/epochs/epoch-001.md` is Epoch 001 v7 (opened 2026-12-29 PST, count reset to n=0 after the knob change, same fixed PF/expectancy thresholds; the v6 sample closed at n=59 valid round trips since 2026-12-19: net -99.73 USDC, PF 0.736, win rate 52.5%, avg net R +0.109R).
- Docs updated: `STARTUP.md`, `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, and `.opencode/skills/desk-trade-analysis/SKILL.md` (v7 version notes and BE cushion check).
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place (same `desk-handoff/` layout, 71 entries, every entry refreshed from the working tree, no secrets/journal/archive/trade DB) so it carries the updated strategy, journal code/tests, docs and skill.
- The running `freqtrade.exe trade ... --strategy DeskStrategy` bot (port 8080) was not restarted by this change; restart it to load the new strategy cushion before the next BE lock arms.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 284 passed.
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK (7,991 lines; 6 archives).
- `.\venv\Scripts\python.exe -m desk journal rotate --reason rules --dry-run` -> "no rows older than rules version v7".
- Restart the desk bot (`.\venv\Scripts\freqtrade.exe trade -c user_data\config.json --strategy DeskStrategy`) to load `be_slippage_buffer = 0.0015`; new v7 trades take a BE lock at `entry * (1 +/- 0.0024)`. Open `http://localhost:8510` and confirm the journal shows v7 rows; `user_data\desk\epochs\epoch-001.md` is the active card.
- Open the handoff zip and verify all 71 entries match the working tree; zip `testzip()` passes.

**Files:** `user_data\strategies\DeskStrategy.py` (gitignored), `desk/journal.py`, `tests/desk/test_strategy.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data\desk\epochs\epoch-001.md` (gitignored), `user_data\desk\epochs\archive\epoch-001-v6.md` (gitignored), `user_data\desk\archive\journal_0006_v6_20261228-20261229.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-28 - Handoff zip refreshed with the pre-execute entry guard and technician JSON repair

**Project:** `freqtrade`
**When:** 2026-12-28 18:44 PST
**Summary:** Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place so the handoff includes the v6 pre-execute entry guard, technician bare-string JSON repair, Desk journal error cards, journal v6 rotation notes, updated docs, and all desk tests.

**Details:**
- Same `desk-handoff/` layout, 71 entries, every entry refreshed from the working tree. No secrets, journal, archive, or trade database.
- Changed entries include `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `FT-OPERATIONS.html`, `FT-OPERATIONS.md`, `HANDOFF-NEW-OPERATOR.md`, `STARTUP.md`, `desk/journal.py`, `desk/orchestrator.py`, `tests/desk/test_journal.py`, and `tests/desk/test_orchestrator.py`. The technician JSON repair files (`desk/report.py`, `tests/desk/test_report.py`) were already current in the previous zip.

**Verify / operate:**
- Open the zip or run the byte comparison script: all 71 entries match the working tree and zip `testzip()` passes.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 283 passed.

**Files:** `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-28 - Pre-execute entry guard closes the stale-snapshot / out-of-zone gap (STRK #58)

**Project:** `freqtrade`
**When:** 2026-12-28 18:38 PST
**Summary:** Every order now rechecks a fresh 1m snapshot immediately before `forceenter` and, when executing from a cycle, rechecks entry-zone drift and first-target R against the live mark. A coin whose review aged during a long multi-coin cycle, or whose price left the zone after committee, is blocked instead of sent. Journal rules bumped to v6.

**Details:**
- Trade #58 (cycle `40d9209a54b9`, STRK long, `fd=1`, 3x, zone `[0.0544, 0.0549]`): v5 checked freshness, zone and reward once at review with mark `0.05469` (9.8 min old) at 01:04:47 UTC Dec 29. Committee returned at 01:07:56 and the fill was `0.05552`, 1.13% above the zone high; the snapshot was about 13 min old by execute and `execute()` never rechecked. The trade stopped at `0.05427` for -17.408 USDC. Long cycles (>25 minutes when several coins reach committee) make this gap more likely, so refreshing before every review or shortening the age limit would cost more and still leave a window.
- `desk/orchestrator.py`: `execute()` accepts optional `entry_zone` and `targets` and calls `_live_entry_check()` after the risk, cooldown, already-open and submission checks and immediately before `entry_tag`/`forceenter`. It reuses `_fresh_snapshot()` (one per-pair archive refresh if stale/missing) and shares `_entry_zone_values`, `_zone_drift`, and `_target_r` with `review()`. It blocks a stale/missing snapshot, invalid zone, live-mark drift above `DESK_MAX_ENTRY_ZONE_DRIFT`, or live first-target reward below `MIN_TARGET_R`, returning `submitted: false` with `guard_status` and `market`, and journaling `risk/blocked` with `check: before_execute` plus live mark/age/zone/target fields. The Desk card shows `Execution: BLOCKED - <reason>`. A passing order records the live `market` on `execute`, and `trade_context` merges it over the older review market.
- `cycle()` passes the reviewed entry zone and technician targets into `execute()`. Only coins actually about to execute pay for this check, so it stays cheap as cycles grow past 25 minutes; no extra refresh was added before committee and the snapshot age limit was not changed. Manual `submit` still enforces snapshot freshness.
- Journal rules bumped to v6 (`CURRENT_RULES_VERSION = 6` in `desk/journal.py`). Rotated the active v5 rows into `user_data/desk/archive/journal_0005_v5_20261227-20261228.jsonl` (1,109 lines; active journal 0 lines); `journal check --include-archive` passes.
- Docs updated: `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, and the v6 journal tests.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 283 passed.
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK, 7,145 total lines (v1-v5 archives, empty active journal ready for v6).
- The next scheduled desk cycle loads the pre-execute guard in a fresh process; no Freqtrade bot restart. A guard block appears in the journal as `stage: risk, status: blocked` with `guard_status` (for example `mark_outside_entry_zone`) and `check: before_execute`, and on the Desk journal card as `Execution: BLOCKED - ...`.

**Files:** `desk/orchestrator.py`, `desk/journal.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data\desk\journal.jsonl` (gitignored), `user_data\desk\archive\journal_0005_v5_20261227-20261228.jsonl` (gitignored)

## 2026-12-28 - Handoff zip refreshed with the technician JSON repair

**Project:** `freqtrade`
**When:** 2026-12-28 08:33 PST
**Summary:** Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place from the current tree so it includes the technician bare-string JSON repair and the Desk journal ERROR card for a technician parse failure.

**Details:**
- Same `desk-handoff/` layout. No secrets, journal, or trade database.
- Refreshed files include `desk/orchestrator.py`, `desk/report.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_report.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, and `CHANGELOG.md`.

**Verify / operate:**
- Open the zip and confirm `desk-handoff/desk/orchestrator.py` contains `_quote_bare_json_values`.

**Files:** `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-28 - Technician parser quotes a bare rationale string

**Project:** `freqtrade`
**When:** 2026-12-28 08:30 PST
**Summary:** The technician JSON repair now wraps an unquoted string value in quotes. The 08:21 PST ONDO short was a complete setup except `"rationale": Regime is trend_down ...`, which is not valid JSON, so the review stopped before the fade. That exact output now parses. A reply that still is not an object stays fail-closed. This is not a rules-version bump.

**Details:**
- `desk/orchestrator.py` `_repair_json_text` already fixed a missing comma between fields and a missing `}` between objects, and only after a strict parse fails. It now also quotes a value that does not start like JSON (quote, bracket, number, true, false, or null). The bare text runs until the next `"key":` or the closing brace, and quotes inside it are escaped. The repaired text still has to decode to an object.
- Checked against the stored ONDO output from cycle `ac9a75b13c61`: pair, side, zone `[0.1444, 0.14475]`, stop `0.022`, targets `[0.1413, 0.1392]`, confidence `0.68`, and the rationale text all come back. Already-quoted JSON is unchanged. The 08:21 review was not replayed and no order was sent.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_orchestrator.py tests\desk\test_report.py -q` -> 90 passed.
- The next scheduled desk cycle loads this in a fresh process. No Freqtrade bot restart.

**Files:** `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`

## 2026-12-28 - Technician JSON errors now show on the desk journal

**Project:** `freqtrade`
**When:** 2026-12-28 08:27 PST
**Summary:** The 08:21 PST cycle's last asset, ONDO short, never appeared on the Desk journal tab. The technician returned a setup whose `rationale` was not a quoted string, the review stopped with no order, and the dashboard dropped the card because an error-only review has no parsed setup.

**Details:**
- Journal cycle `ac9a75b13c61` at 2026-12-28 16:21:31Z (08:21 PST), parent cycle `c300d3804548` (`reviewed` 6, `agreed` 0, `submitted` 0). The technician output was otherwise a valid short (`entry_zone` [0.1444, 0.14475], stop 2.2%, targets 0.1413 and 0.1392) but `rationale` started as bare text. The parser error is `Expecting value: line 9 column 16`. The desk logged `technician/error` and did not fade or submit. That fail-closed stop is correct.
- `desk/report.py` kept a review only when it had a technician, backtest, sentiment, committee, close, or skip reason. An error row sets none of those, so the card vanished. Error reviews are now kept, and the error row's pair and side are copied onto the card. The brief reads `ONDO/USDC:USDC SHORT` and `Decision: ERROR at the technician stage`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_report.py -q` -> 20 passed.
- Refresh the dashboard on port 8510. The top Desk journal card should be the ONDO short error. No bot restart.

**Files:** `desk/report.py`, `tests/desk/test_report.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`

## 2026-12-27 - Handoff zip refreshed with the newest-closed-trades fix

**Project:** `freqtrade`
**When:** 2026-12-27 16:01 PST
**Summary:** Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place from the current tree so it includes the closed-trades table fix (newest closes, trade id, stale-client fallback) that is on `origin/develop` as `a7c04231c`.

**Details:**
- Same `desk-handoff/` layout, 71 entries, zip test passed. No secrets, journal, or trade database.
- Refreshed files include `dashboard.py`, `desk/dashboard_view.py`, `desk/orchestrator.py`, `tests/desk/test_dashboard_view.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, and `CHANGELOG.md`.

**Verify / operate:**
- Open the zip and confirm `desk-handoff/dashboard.py` contains `_recent_closed`.

**Files:** `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-27 - Closed-trades table was keeping the oldest 50

**Project:** `freqtrade`
**When:** 2026-12-27 15:49 PST
**Summary:** The Streamlit closed-trades table stopped at trade 50 because the sidebar limit asked the bot for the oldest 50 ids. It now asks for the most recently closed trades, shows the trade id, and the loss-cooldown and close-sync reads use that same newest-first order. The first version of that call made the table blank on the dashboard process that has been up since 2026-12-24: that process still has the older `FreqtradeAPI.trades(limit)` and the new `order_by_id` argument raised `TypeError`, which the page swallowed. It now falls back to a wide fetch and keeps the latest closes locally. Trades 51 and 52 were in the database the whole time; the v5 entry guard did not drop them.

**Details:**
- `dashboard.py` called `API.trades(limit=closed_limit)` and the client default `order_by_id=True` is ascending trade id. With the slider at 50, the REST history returned trades 1 through 50 and the table never received STRK #51 or SUPER #52. The call now passes `order_by_id=False` (close date descending). The closed table also shows the bot trade id, and the dataframe has an accessible name.
- The dashboard process on port 8510 was started 2026-12-24 13:33 PST, before `desk/ft_api.py` learned `order_by_id` (2026-12-25 10:49 PST). Streamlit reruns `dashboard.py` but keeps that already-imported client, so `trades(..., order_by_id=False)` raised `TypeError` and `_safe` turned it into "No closed trades yet." `_recent_closed` catches that `TypeError`, calls the old `trades()` (server default up to 500 oldest rows), and sorts by `close_date` descending before applying the slider. A real API failure is shown with `st.error` instead of an empty table.
- `desk/orchestrator.py`: `loss_cooldown` (limit 50) and `sync_closes` (limit 100) had the same oldest-first default. A book longer than the limit would miss a loss that just closed, and close sync would eventually stop journaling new closes. Both now request newest-first. Archive watch already did.
- Not a journal-rules change. No rotation, no config or strategy edit, no bot restart required for the brain. The dashboard process has to rerun to pick up `dashboard.py`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_dashboard_view.py tests\desk\test_orchestrator.py -q`
- Refresh `http://localhost:8510`, open Closed trades. The first rows should be trade 52 SUPER and trade 51 STRK while the slider is still 50.
- A long-running dashboard started before this edit needs a rerun or restart. The scheduled desk cycle picks up the cooldown and close-sync change in a fresh process.

**Files:** `dashboard.py`, `desk/dashboard_view.py`, `desk/orchestrator.py`, `tests/desk/test_dashboard_view.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`

## 2026-12-27 - Journal rules v5: deterministic entry guard (fresh snapshot + entry-zone drift)

**Project:** `freqtrade`
**When:** 2026-12-27 07:21 PST
**Summary:** The desk review now refuses to enter on a stale 1m archive snapshot or when the live mark is far outside the technician's planned entry zone. It refreshes the pair once when stale, carries mark + snapshot age + zone drift into the committee prompt and `trade_context`, and journals the guard skips. The immediate trigger was KAITO trade 50, where a ~19-minute-old snapshot reached the technician and the market fill landed 0.78% above the planned zone. Journal rules bumped to v5 and all 25 active v4 rows were archived first.

**Details:**
- `desk/config.py`: new `max_snapshot_age_min` (default `10.0`, `DESK_MAX_SNAPSHOT_AGE_MIN`) and `max_entry_zone_drift` (default `0.005`, `DESK_MAX_ENTRY_ZONE_DRIFT`). Both are recorded on `cycle/start`.
- `desk/market.py`: new `format_snapshot(snap, hours=24)` so the technician prompt and the guard read the same snapshot dict; `snapshot_text` delegates to it. Missing `age_min` renders as `unknown`; bars and errors are handled without crashing.
- `desk/orchestrator.py`: snapshot freshness is checked before the technician and again after the technician/fade/slot checks. A missing/error snapshot, missing `age_min`, or age above `max_snapshot_age_min` triggers one per-pair archive refresh; if still unusable the review is dropped at `stage="pre_entry"` and journaled as `stage="skipped"`, `status="stale_snapshot"` (`check` = `before_technician` or `after_technician`, with age/mark). After the technician, `entry_zone` must be a valid two-value positive range (`entry_zone_invalid` otherwise), and the mark must sit inside the zone or within the drift allowance of the nearest edge (`mark_outside_entry_zone` with mark, zone, drift direction, drift, and age). Passing setups carry `market` (`mark`, `archive_age_min`, `entry_zone`, `zone_drift`) into the committee prompt `Market check:` line, the committee journal payload, the review return, and `trade_context` top-level fields. Fill-in fixtures in tests now use fresh ages and zones; the fail-closed paths are covered.
- `desk/report.py`: skipped rows remember `skip_status`; entry-guard skips are labeled `SKIPPED at pre-entry` even when the technician never ran (stale snapshot before technician), while the existing `already_open` pre-fade label stays.
- `desk/journal.py`: `CURRENT_RULES_VERSION = 5` with `RULES_VERSION_NOTES[5]`. Rotation 2026-12-27 07:18 PST: no live `cycle.lock`; archived 25 active v4 rows (26,393 bytes, sha256 `f09ced136d7140347f7d9ab8a7856ab4c833dcee82a597ef7f5b6dfa63e9c422`) to `user_data\desk\archive\journal_0004_v4_20261227-20261227.jsonl`; active `journal.jsonl` is 0 lines/0 bytes. `journal check --include-archive` OK: 6,036 lines total (v1 3,253, v2 1,244, v3 1,514, v4 25).
- Docs: updated `FT-OPERATIONS.md` and regenerated `FT-OPERATIONS.html` (Python-Markdown tables + fenced_code, same wrapper/CSS), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/agents/desk-committee.md` (market check input), and `.opencode/skills/desk-trade-analysis/SKILL.md` (v5 rules and trade review fields). Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place with the current files (71 entries, including `tests\desk\test_market.py`; no secrets, journal, or trade DB).
- The KAITO trade 50 report-only review remains the evidence for the thresholds: mark drift was 0.25%+ on about 15 of 47 historical trades and 0.5%+ on 8; 10-minute freshness accommodates the archive's last-closed-bar lag that a 5-minute limit would reject.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 272 passed.
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK, active empty, four archives.
- `.\venv\Scripts\python.exe -m desk report` -> a stale-snapshot skip shows `SKIPPED at pre-entry` with the age reason; a drift skip shows the mark/zone/drift reason.
- New cycles append `rules_version: 5` rows. Restart or let the scheduled desk cycle pick up the changed `desk` code; no Freqtrade bot process restart is required for the brain guard, and no live trading was enabled.

**Files:** `desk/config.py`, `desk/market.py`, `desk/orchestrator.py`, `desk/report.py`, `desk/journal.py`, `tests/desk/test_orchestrator.py`, `tests/desk/test_journal.py`, `tests/desk/test_report.py`, `tests/desk/test_market.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/agents/desk-committee.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data\desk\journal.jsonl` (gitignored), `user_data\desk\archive\journal_0004_v4_20261227-20261227.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-27 - Journal rules v4: guardrail/funding/scout fixes archived

**Project:** `freqtrade`
**When:** 2026-12-27 06:32 PST
**Summary:** Bumped the desk decision-journal rules generation to v4 after the backtest PF/Sharpe + Monte Carlo/walk-forward guardrail, paginated Hyperliquid funding history, and deterministic scout JSON repair. Rotated all 1,514 active v3 rows into `journal_0003_v3_20261225-20261227.jsonl`; the active journal is empty and the next cycle stamps rows v4. Rebuilt the handoff zip with these updates.

**Details:**
- `desk/journal.py`: `CURRENT_RULES_VERSION = 4` with a `RULES_VERSION_NOTES` entry; `journal rotate --reason rules` archives v3 rows and leaves v4 rows active.
- Rotation 2026-12-27 06:31 PST: no live `cycle.lock`/`.journal.lock`; archived 1,514 v3 rows (1,468,439 bytes, sha256 `3eb022110041100dcef4dc70f5740fc9f567ba007e6b56becbfdedddd426fa22`) to `user_data/desk/archive/journal_0003_v3_20261225-20261227.jsonl`; active `journal.jsonl` 0 lines/0 bytes. `journal check --include-archive` OK: 6,011 lines total (v1 3,253, v2 1,244, v3 1,514).
- Updated `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, the trade-analysis skill, and `tests/desk/test_journal.py` (v4 roundtrip and v3-to-v4 rotation test).
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place with the current desk files and docs (same `desk-handoff/` layout, 70 entries, no secrets/journal/trade DB), including the 2026-12-27 backtest guardrails, funding pagination/rebuild, scout JSON repair, and journal v4 docs.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` -> OK, active empty, three archives.
- `.\venv\Scripts\python.exe -m pytest tests/desk -q` -> 256 passed.
- The next desk cycle appends `rules_version: 4` rows to `user_data\desk\journal.jsonl`. No freqtrade bot restart needed.

**Files:** `desk/journal.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data/desk/journal.jsonl` (gitignored), `user_data/desk/archive/journal_0003_v3_20261225-20261227.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-27 - Backtest guardrails, funding cache pagination, scout JSON repair

**Project:** `freqtrade`
**When:** 2026-12-27 06:20 PST
**Summary:** A backtest that fails the profit-factor/Sharpe floor or optional Monte Carlo/walk-forward guard is now dropped before sentiment and committee calls, the funding cache rebuilds full hourly history across Hyperliquid's 500-row page cap, and malformed scout JSON gets a deterministic repair pass. DYM trade 47 was reviewed for the BE-lock question only; `be_slippage_buffer` stays at 0.0005 as the operator decided.

**Details:**
- Committee guardrail: `desk/orchestrator.py` adds a deterministic pre-committee gate after the 30-trade check. It drops a setup when `profit_factor < 1.0`, `sharpe <= 0`, either field is missing (fail closed), `walk_forward.verdict` is `fragile`, or `monte_carlo.prob_positive < 0.6`. The drop is journaled with the metrics and gate values. `.opencode/agents/desk-committee.md` now lists the PF/Sharpe floor, and `.opencode/agents/desk-backtester.md` requires copying all fields from the deterministic backtest, including `funding`, `basket`, `trades_per_pair`, `primary`, `walk_forward` and `monte_carlo`.
- Funding cache: `desk/backtest.py` `_fetch_funding` now pages `fundingHistory` with a `startTime` cursor past the 500-row API cap, floors Hyperliquid's millisecond timestamps to the hour, and deduplicates. `_fill_funding` also floors timestamps before reindexing so real rates are not replaced by `DEFAULT_FUNDING_RATE`. All 43 local `*-1h-funding_rate.parquet` caches under `user_data/data/hyperliquid/futures/` were rebuilt; e.g. WLD now has 1120 non-default hourly rates instead of 5, DYM 126 instead of 0.
- Scout JSON errors: `desk/orchestrator.py` `parse_json` retries once on deterministically repaired text only after strict parsing fails. Repair handles missing commas between fields, a missing closing `}` before the next candidate object, and trailing commas. Both captured malformed outputs parse to all 6 candidates; `.opencode/agents/desk-scout.md` now warns about commas, closing braces and exact keys (`invalidation`).
- DYM trade 47 BE-lock check (report only, no strategy change): entry 0.00857 short, amount 86685.1, funding cost 0.4238955, fees 0.6682121. Breakeven exit is 0.0085574; the current 0.0005 buffer gives raw lock 0.008558, stored stop 0.00855 after tick rounding, and the observed fill 0.00856 (one tick over) produced net -0.2253. Positive net with that same one-tick overshoot needs `be_slippage_buffer` > 0.00143372 (stored stop 0.00854, fill 0.00855, net +0.6420); with zero overshoot the current stored 0.00855 stop would already have closed at +0.6420.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests/desk/test_orchestrator.py tests/desk/test_backtest.py tests/desk/test_analytics.py -q` (87 passed).
- Check funding cache: read a `*-1h-funding_rate.parquet` under `user_data/data/hyperliquid/futures/` and confirm varied non-default rates and hourly `date` values.
- DYM trade 47 answer summary: current buffer stays; minimum buffer for positive under the observed one-tick overshoot is ~0.001434 (0.1434%).

**Files:** `desk/orchestrator.py`, `desk/backtest.py`, `.opencode/agents/desk-committee.md`, `.opencode/agents/desk-backtester.md`, `.opencode/agents/desk-scout.md`, `tests/desk/test_orchestrator.py`, `tests/desk/test_backtest.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-25 - Closed trades refresh their own 1m archive

**Project:** `freqtrade`
**When:** 2026-12-25 10:35 PST
**Summary:** A closed desk trade now schedules a 1-minute archive refresh for that coin after the exit minute settles, and a second refresh 30 minutes later, so a review can see the trade and its forward path without waiting for the next hourly cycle.

**Details:**
- `desk archive-watch` polls the bot REST API (newest closed trades first). A trade whose `enter_tag` starts with `desk:` is queued in `user_data/desk/archive_watch.json`. The close refresh waits until that minute has closed (default 75 seconds). The horizon refresh is 30 minutes after the close (`DESK_ARCHIVE_HORIZON_MINUTES`). Closes older than the horizon plus 20 minutes are marked seen and not fetched.
- The watcher calls `scripts/hl_1m_archive.py --coins COIN --lock-wait 0`. Exit code 2 leaves the job queued. A coin that keeps failing is dropped after 3 attempts. No strategy change and no bot restart.
- Archive safety: the forming minute is dropped; `_manifest.json` is merged per coin so `--coins SUPER` no longer erases the other coins; writers take `_archive.lock` (OS lock, released on crash) and parquet temp names are unique per process. `--lock-wait` defaults to 240 seconds. `--dry-run` does not lock.
- Installer: `scripts\install_desk_archive_watch_task.ps1` registers `Desk_Archive_Watch` every minute. On BOT-HOUSE it is installed and running as SYSTEM (Logon Mode Interactive/Background, hidden, every 1 minute). Last result 0 at 2026-12-25 10:47 PST. It runs with no user logged on. Reinstall or remove with the same script (`-RunAsSystem` needs an elevated shell).
- Verified with `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 248 passed, plus `scripts\hl_1m_archive.py --self-test`.

**Verify / operate:**
- One pass: `.\venv\Scripts\python.exe -m desk archive-watch --once`
- Install on BOT-HOUSE: `powershell -ExecutionPolicy Bypass -File scripts\install_desk_archive_watch_task.ps1`
- After a desk close, `user_data\desk\archive_watch.json` has a `close` job (or it has already run) and a later `horizon` job. `_manifest.json` still lists every coin after a one-coin refresh.

**Files:** `scripts/hl_1m_archive.py`, `desk/archive_watch.py`, `desk/__main__.py`, `desk/ft_api.py`, `scripts/run_desk_archive_watch.ps1`, `scripts/install_desk_archive_watch_task.ps1`, `tests/desk/test_hl_1m_archive.py`, `tests/desk/test_archive_watch.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `AGENTS.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`

## 2026-12-25 - trade_context rows join the candidate cycle id

**Project:** `freqtrade`
**When:** 2026-12-25 10:10 PST
**Summary:** The `trade_context` journal row written after a submitted entry now uses the candidate review/action cycle id, matching the entry tag, `risk`, and `execute` rows instead of the outer cycle id.

**Details:**
- `Orchestrator._cycle` passed its outer cycle id to `journal_trade_context`, while `review()`, `execute()` and the entry tag `desk:<cycle>:sl=...` used the candidate cycle id created inside `review()`. The mismatch was visible on trade 34 (`trade_context` under outer `fff7ec532b3a`, trade/tag/risk/execute under `ff0dad8e649a`) and on earlier submitted entries, breaking cycle-id joins between `trade_context` and the rest of the entry audit trail.
- `desk/orchestrator.py` now passes `action.get("cycle_id") or review.get("cycle_id") or cycle_id`.
- Added `test_cycle_trade_context_uses_candidate_cycle_id` in `tests/desk/test_orchestrator.py`: a submitted cycle must write `execute` and `trade_context` with the same candidate cycle id, distinct from the outer cycle-start id, and the entry tag must carry that id.
- Verified with `.\\venv\\Scripts\\python.exe -m pytest tests\\desk -q` -> 229 passed. No bot restart needed; each desk cycle is a separate process.

**Verify / operate:**
- In new journal rows, `trade_context.cycle_id` equals the same trade's `execute.cycle_id`, `risk.cycle_id` and the `desk:<cycle>` entry-tag prefix.
- Historical rows keep the old outer cycle id; join historical trades by `trade_context.payload.trade_id` or by the execute row/tag cycle id.

**Files:** `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-25 - Open trades table keeps fixed column order and sorts profit USDC descending

**Project:** `freqtrade`
**When:** 2026-12-25 09:36 PST
**Summary:** The dashboard Open trades table now keeps the screenshot column order and defaults to most profitable trade first by `profit USDC`.

**Details:**
- `desk/dashboard_view.py`: added `OPEN_COLUMNS` with the fixed order `pair`, `direction`, `leverage`, `stake`, `entry`, `current`, `stop`, `fee_be_lock`, `profit USDC`, `profit %`, `Stop R`, `R now`, `Peak R`, `Trail armed`, `liquidation`, `opened`. `open_frame` sorts rows by rounded `profit USDC` descending (stable) and keeps that column order, including for an empty frame.
- `dashboard.py`: passes `column_order=OPEN_COLUMNS` and an accessible `alt` to the Open trades `st.dataframe`. Clicking a header still re-sorts in the browser.
- Verified with `tests/desk/test_dashboard_view.py` (column order, descending profit sort, empty frame) and a headless Streamlit agent-API snapshot on port 8765: the first dataframe exposes the 16-column `column_order` list and the live SUPER open trade.
- Updated `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, and the handoff zip.

**Verify / operate:**
- Refresh `http://localhost:8510` (the running Streamlit server hot-reloads; restart the dashboard if needed). Open trades lists columns in the fixed order and the most profitable trade first.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_dashboard_view.py -q`

**Files:** `dashboard.py`, `desk/dashboard_view.py`, `tests/desk/test_dashboard_view.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `HANDOFF-NEW-OPERATOR.md`, `CHANGELOG.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-25 - Journal rules v3: v2 rows archived, active journal starts clean for v3

**Project:** `freqtrade`
**When:** 2026-12-25 08:52 PST
**Summary:** Bumped the desk decision-journal rules generation to v3 after the fade-skip, full-candle signal-flip delay and exchange-max leverage fixes. All 1,244 active v2 rows were cleanly archived as `journal_0002_v2_20261223-20261225.jsonl`; the active journal is empty and the next rows will be stamped v3.

**Details:**
- `desk/journal.py`: `CURRENT_RULES_VERSION = 3` with a `RULES_VERSION_NOTES` entry. `journal rotate --reason rules` selects v1/v2 rows and leaves v3 rows active.
- Fixed `DecisionJournal._inspect_file` so a zero-byte active journal reports 0 lines instead of one blank-line error. A rules rotation can now leave the active file empty and still pass `journal check --include-archive`.
- At 08:51 PST no `cycle.lock`, `.journal.lock` or rotation marker was present. The dry-run matched the live rotation: 1,244 v2 rows archived to `user_data\desk\archive\journal_0002_v2_20261223-20261225.jsonl` (1,244 lines, 1,076,317 bytes, sha256 `5e867eae54a0f591b26cc05f8af8e6a4cde74128c93abb546ba0c43b3d129c6f`), active 0 lines / 0 bytes, verified true. Sequence 0003 is next for a future archive.
- Updated `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, the trade-analysis skill, `tests/desk/test_journal.py` (v3 roundtrip and v2-to-v3 rotation tests), and the handoff zip. No freqtrade bot restart was needed or performed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` prints `Journal check: OK` (4,497 lines: v1 3,253, v2 1,244).
- `.\venv\Scripts\python.exe -m desk journal archives` lists archive 0001 v1 and archive 0002 v2.
- The next desk cycle appends `rules_version: 3` rows to `user_data\desk\journal.jsonl`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 226 passed.

**Files:** `desk/journal.py`, `tests/desk/test_journal.py`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `CHANGELOG.md`, `user_data/desk/journal.jsonl`, `user_data/desk/archive/journal_0002_v2_20261223-20261225.jsonl` (gitignored), `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-25 - Faded trades skip signal flip; plans capped at pair exchange leverage

**Project:** `freqtrade`
**When:** 2026-12-25 08:38 PST
**Summary:** `desk_signal_flip` no longer closes a faded trade, and any signal flip now needs a completed 5m candle opened at or after entry. The desk risk guard also caps plan leverage at each pair's Hyperliquid exchange maximum before sizing, so a plan cannot approve 5x on a 3x coin like SUPER. Unknown exchange caps are rejected. The live bot was not restarted.

**Details:**
- SUPER short #33 opened at 16:09:41 UTC with tag `desk:9920a1e39b84:sl=0.0150:fd=1` and closed 31.65s later at 16:10:13 UTC via `desk_signal_flip` for -0.088 USDC. The 16:05 5m candle closed at 16:10:00 with a bullish EMA9/21 cross, so the fade setup's opposing pre-entry candle triggered the exit. SUPER's Hyperliquid `maxLeverage` is 3; the committee and risk plan used 5x, the plan margin/risk were sized at 5x (248.13 margin, 18.61 risk), and the broker opened 3x while `trade_context` logged leverage 5.0.
- `DeskStrategy.fade_from_tag` reads `fd=1` from the entry tag. `custom_exit` skips `desk_signal_flip` for faded entries. `_ema_flip(pair, trade, current_time)` now requires a usable `trade.open_date_utc`, a `date` column, last candle open `>= open_date_utc`, and last candle open + 5m `<= current_time`; missing timing fails closed. The live strategy change needs a freqtrade bot restart to reload.
- New `desk/exchange_limits.py` fetches Hyperliquid `POST /info {"type": "meta"}`, parses `universe[].maxLeverage` per coin, and caches the map for 1 hour (stale cache kept on refresh failure). `Orchestrator.execute` caps `min(requested, exchange_max)` before `OrderPlan` and risk evaluation, records `requested_leverage` and `exchange_max_leverage` on the `risk` journal row, rejects with `exchange max leverage unavailable for <pair>` when no cap resolves, and `journal_trade_context` logs the decision leverage. The committee prompt now names the pair's exchange maximum; `desk-committee`, `desk-executor`, the trade-analysis skill, and ops/startup/handoff docs were updated. Each desk cycle is a new process, so the leverage cap needs no bot restart.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with both fixes, the new module and test, and the refreshed docs and `FT-OPERATIONS.html`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_strategy.py tests\desk\test_exchange_limits.py tests\desk\test_orchestrator.py -q`
- Restart the freqtrade bot when convenient so `DeskStrategy.py` reloads the fade skip and full-candle delay. Do not restart it unless the operator asks.
- After the next SUPER plan, the journal `risk` row should show `plan.leverage <= 3.0`, `exchange_max_leverage = 3.0`, and a matching `trade_context` leverage.

**Files:** `user_data/strategies/DeskStrategy.py`, `desk/exchange_limits.py`, `desk/orchestrator.py`, `desk/risk.py`, `tests/desk/test_strategy.py`, `tests/desk/test_exchange_limits.py`, `tests/desk/test_orchestrator.py`, `.opencode/agents/desk-committee.md`, `.opencode/agents/desk-executor.md`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `FT-OPERATIONS.md`, `FT-OPERATIONS.html`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-25 - Stale exit can fire because custom_exit is now called

**Project:** `freqtrade`
**When:** 2026-12-25 06:41 PST
**Summary:** `desk_stale` never ran in the dry-run bot because `use_exit_signal` was false, and Freqtrade does not call `custom_exit` in that case. The flag is now true. The 90-minute and 0.25R knobs are unchanged.

**Details:**
- XRP short #27 held from 16:20 PST on 2026-12-24 to 01:44 PST on 2026-12-25 with a peak of 0.13R, then stopped for -21.65 USDC. `desk_stale` should have exited near 17:50 PST at about -0.38R. `DeskStrategy.custom_exit` already returned `desk_stale` when called directly. The live path never called it.
- Freqtrade's `should_exit` wraps `custom_exit` inside `if self.use_exit_signal`. The strategy set that flag false to suppress indicator exits, which also disabled the stale, max-hold, 7R, max-loss, signal-flip and BTC-reversion callbacks. `populate_exit_trend` still sets no exit column, so turning the flag on does not add indicator exits. `exit_profit_only` stays false, so a stale exit can close a trade that is still red.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with this stale-exit fix.

**Verify / operate:**
- Restart the freqtrade bot so the running strategy reloads. The desk cycle process does not load this file.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_strategy.py -q -k "stale_exit or use_exit_signal"`

**Files:** `user_data/strategies/DeskStrategy.py`, `tests/desk/test_strategy.py`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-24 - Journal dashboard shows a SKIPPED card for guard drops

**Project:** `freqtrade`
**When:** 2026-12-24 13:24 PST
**Summary:** A pair the already-open guard drops before the technician now appears on the Desk journal tab as a SKIPPED card with the guard's reason.

**Details:**
- The 13:00 PST cycle wrote `already open: PUMP/USDC:USDC short trade 23`, but that cycle had no technician row, and the dashboard only built cards for reviews that reached technician, backtest, sentiment, committee, or a close.
- `cycle_reviews` now keeps a skipped review. The card headline uses the journal pair and side. A drop before the technician says `SKIPPED at pre-fade` plus the stored reason, because that headline side is still the scout's candidate. A skip after the fade still says `SKIPPED at pre-entry`. A pure skip does not add a "Backtest: not run" line.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with this journal-card change.

**Verify / operate:**
- Restart or refresh the dashboard on port 8510. The PUMP drop should read `PUMP/USDC:USDC LONG` and `SKIPPED at pre-fade - already open: PUMP/USDC:USDC short trade 23`. The journal side on that row is the candidate side before the fade.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_report.py -q -k already_open_skip`

**Files:** `desk/report.py`, `tests/desk/test_report.py`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-24 - Refuse a new order when that pair is already open

**Project:** `freqtrade`
**When:** 2026-12-24 11:28 PST
**Summary:** The desk no longer submits a second order in a pair that already has an open trade. Freqtrade was merging those orders into the live trade and loosening a stop that had already locked.

**Details:**
- PUMP short #23 was opened at 07:32 PST (244,813 at 0.003050, stop 3.9%). At 11:08 the breakeven lock tightened the stop to 0.003046. At 11:12 the cycle agreed another faded PUMP short and `forceenter` added 249,964 at 0.002992 into the same trade. The stop was rewritten to 0.003139, the old 3.9% tag on the new average, and the measured peak fell from 0.54R to 0.30R so the lock disarmed. JUP #21 and ONDO #19 did the same earlier.
- `desk/orchestrator.py` now checks open trades by pair. `review` drops the pair before the technician. `execute` blocks after the risk approval and does not call `forceenter`. Either side of an open pair is refused. The journal status is `already_open` or a risk block whose reason names the trade id.
- The live PUMP #23 stop is unchanged by this patch. Only later orders are refused.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with this guard.

**Verify / operate:**
- The next cycle skips a pair that is already on the book. No bot restart; each cycle is a new process.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_orchestrator.py -q -k "already_open or add_to_an_open"`

**Files:** `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-24 - Scout scan now passes Laguna instead of the OpenCode default

**Project:** `freqtrade`
**When:** 2026-12-24 11:08 PST
**Summary:** The hourly scout was running on Kimi K3 because the scan stage did not pass a model, so OpenCode used the global default `nim-proxy/nim-kimi`.

**Details:**
- `desk-scout.md` and every agent-health check still assigned `nvidia/poolside/laguna-xs-2.1`. The 11:05 PST scan journaled `"model": null` and `attempts: 1`.
- Analysis retries only applied to stages named scout, technician, backtest, sentiment, and committee. The scout call uses stage `scan`, so `_agent` skipped the model chain and ran `opencode run --agent desk-scout` with no `-m`. The user config default is `nim-proxy/nim-kimi`.
- `RETRYABLE_STAGES` now includes `scan`. The scout gets Laguna first, then the roster fallbacks, and the journal records the model that actually ran. The cycle already in progress is not changed.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with this scan-stage fix.

**Verify / operate:**
- The next cycle's scan line should show `model` `nvidia/poolside/laguna-xs-2.1`, not null.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_orchestrator.py -q -k "scan_stage or executor_is_never"`

**Files:** `desk/orchestrator.py`, `tests/desk/test_orchestrator.py`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-24 - Backtester on Lightning, executor on Nano Omni

**Project:** `freqtrade`
**When:** 2026-12-24 10:51 PST
**Summary:** Replaced timing-out Inkling-2-mini with Nemotron 3.5 Lightning for the backtester and Nemotron 3 Nano Omni for the executor.

**Details:**
- A real SOL short backtest (`--stop 0.0084`, entry 61.3-61.5, target 60.57) was run directly and returned 124 trades, profit factor 1.425, expectancy 0.002376. The same prompt was given to the desk-backtester agent on four NVIDIA models.
- `nemotron-3-nano-omni-30b-a3b-reasoning` returned those exact figures in 70s. `nemotron-3.5-lightning-30b-a3b` matched them in 111s. `minimax-m3.1-flash` and `inkling-2-small` were still running at the 150s cutoff. Inkling-2-mini was already falling over to Gemini Flash-Lite on live cycles.
- The operator chose Lightning for the backtester and Nano Omni for the executor. Live agent files, the `--nvidia` profile, and the first roster slot for each role now point there. Gemini Flash-Lite stays the next fallback. Inkling-2-mini is no longer the first backtester preference.

**Verify / operate:**
- The next scheduled cycle picks this up by itself. No bot restart.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_agent_health.py -q`

**Files:** `.opencode/agents/desk-backtester.md`, `.opencode/agents/desk-executor.md`, `desk/agent_health.py`, `desk/agent_models.json`, `tests/desk/test_agent_health.py`, `FT-OPERATIONS.md`, `STARTUP.md`

## 2026-12-24 - Journal cards show the faded side and the execution result

**Project:** `freqtrade`
**When:** 2026-12-24 07:35 PST
**Summary:** Desk journal cards now show the side the desk actually trades after a fade, and they include the submit or cooldown result that used to be written on a different cycle id.

**Details:**
- `desk/report.py` applies the `fade/applied` row when rebuilding a review, so a technician long that was faded is labeled SHORT, with a line naming the technician's original side. Risk and execute rows that `execute()` wrote under a new cycle id are attached to that review.
- `dashboard.py` titles the card BLOCKED, REJECTED, or SUBMITTED when that is what happened, instead of leaving an agreed fade labeled only AGREE.
- `desk/orchestrator.py` now passes the review cycle id into `execute()` and records `trade_context` with the traded side. New rows no longer split the block off the agreement card.
- The 07:26 PST JUP card was this bug: the committee agreed a faded short and the order was added to the already-open JUP short #21 (second sell, 3,683 coins at 0.20268). The book still shows one JUP row because Freqtrade merged the add.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with this card fix (`desk/report.py`, `dashboard.py`, `desk/orchestrator.py`, the report test, and the regenerated `FT-OPERATIONS.html`).

**Verify / operate:**
- Restart the dashboard on port 8510. The JUP card should read `JUP/USDC:USDC SHORT` and `Execution: SUBMITTED trade 21`.
- `.\venv\Scripts\python.exe -m pytest tests\desk\test_report.py tests\desk\test_orchestrator.py -q`

**Files:** `desk/report.py`, `desk/orchestrator.py`, `dashboard.py`, `tests/desk/test_report.py`, `FT-OPERATIONS.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-23 - First journal rotation: v1 archive, v2 rows stay active

**Project:** `freqtrade`
**When:** 2026-12-23 20:32 PST
**Summary:** After the desk cycle finished and `cycle.lock` cleared, the live decision journal was split: 3,253 pre-restart rows are archived as rules v1 and 67 post-restart rows stay active as rules v2.

**Details:**
- At 20:31 PST `user_data/desk/cycle.lock` was gone, and neither `.journal.lock` nor a rotation marker was present. No cycle id appeared on both sides of the 2026-12-24T02:58:57Z restart cut.
- Stamped the 67 rows at or after that cut with `rules_version` 2. The 3,253 earlier rows were left without a version so they count as v1. Their original line text was not rewritten.
- `python -m desk journal rotate --reason rules` wrote `user_data/desk/archive/journal_0001_v1_20261212-20261223.jsonl` (3,253 lines, 3,316,983 bytes, sha256 `43350035d6ab76160213da42dc0acbf143694394e49ab0966f4cf179b711cf7c`). The active journal is 67 lines and 65,857 bytes.
- `journal check --include-archive` returned OK: 3,320 lines, versions v1 3,253 and v2 67. The one-time backup is `user_data/desk/archive/journal.pre-rotation.bak`. The recovery marker and journal lock were removed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk journal archives`
- `.\venv\Scripts\python.exe -m desk journal check --include-archive` prints `Journal check: OK`.

**Files:** `user_data/desk/journal.jsonl`, `user_data/desk/archive/journal_0001_v1_20261212-20261223.jsonl`, `user_data/desk/archive/journal.pre-rotation.bak` (all gitignored)

## 2026-12-23 - Decision journal archives by Pacific day and rules version

**Project:** `freqtrade`
**When:** 2026-12-23 20:16 PST
**Summary:** The decision journal now rotates completed Pacific days and older rules versions into `user_data/desk/archive/` so the active file stays small while history remains searchable.

**Details:**
- `desk/journal.py` stamps every new row with `rules_version` (current generation v2, the 2026-12-23 18:58:57 PST BE-lock restart). A historical row with no version counts as v1.
- Threshold rotation (2,500 lines) archives every finished prior Pacific day and keeps today active. `--reason rules` archives rows from older rules versions, including today's. A cycle is never split, and rotation refuses a live `cycle.lock`.
- Writes and rotations share `.journal.lock`. Rotation uses temp files, SHA-256 and line-count checks, a recovery marker, and a one-time `journal.pre-rotation.bak`.
- CLI: `journal archives`, `journal check [--include-archive]`, `journal rotate [--dry-run] [--reason threshold|rules] [--force]`, plus `--include-archive` on `journal` and `report`. Recent `read(limit=N)` already falls back into archives.
- After a completed cycle the orchestrator rotates on the threshold and records a warning instead of failing the cycle. `sync_closes` dedupes against archived close rows.
- The live journal was not rotated in this change: `user_data/desk/cycle.lock` is a dead pid (14528) but is still inside the 90-minute stale window (written 20:01 PST). A dry-run on a copy planned `journal_0001_v1_20261212-20261223.jsonl` (3,253 pre-restart rows) and left the post-restart v2 rows active.
- Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` in place (same `desk-handoff/` layout, no secrets, no journal or trade DB). `FT-OPERATIONS.html` was regenerated from the updated markdown.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 203 passed.
- After `cycle.lock` is gone or older than 90 minutes: stamp post-restart rows with `rules_version` 2, then `python -m desk journal rotate --reason rules --dry-run` and, if the plan matches, run it without `--dry-run`.
- `python -m desk journal check --include-archive` should print `Journal check: OK`.

**Files:** `desk/journal.py`, `desk/__main__.py`, `desk/orchestrator.py`, `dashboard.py`, `tests/desk/test_journal.py`, `tests/desk/test_orchestrator.py`, `.opencode/skills/desk-trade-analysis/SKILL.md`, `FT-OPERATIONS.md`, `STARTUP.md`, `HANDOFF-NEW-OPERATOR.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-23 - --openfree roster: SubQ Savant retired, DeepSeek V4.1 Flash replaces it

**Project:** `freqtrade`
**When:** 2026-12-23 18:40 PST
**Summary:** Replaced retired SubQ Savant 1.4 Free with DeepSeek V4.1 Flash 1214 Free (`opencode/deepseek-v4.1-flash-free#high`) in the `--openfree` profile and every desk roster fallback that listed it.

**Details:**
- `desk/agent_health.py`: `PROFILES["openfree"]` now assigns `opencode/deepseek-v4.1-flash-free#high` to `desk-backtester` and `desk-committee` (the two roles that shared SubQ). Verified the model with `probe_model` (`#high` and the base model both returned `ok`).
- `desk/agent_models.json`: removed all six SubQ backup entries. DeepSeek took each slot; on scout and technician, where DeepSeek was already listed later, the duplicate was removed and DeepSeek moved into SubQ's earlier preference position.
- `--nvidia` and `--subscribed` never referenced SubQ, so their fixed maps are unchanged. `--mixmodel` restores each roster's first preference, and no first preference was SubQ; its fallbacks still benefit from the roster cleanup.
- Live `.opencode/agents/desk-*.md` files were not changed - the desk remains on its current `--nvidia` assignments. Run `agent-check --openfree --apply` to switch.
- `HANDOFF-NEW-OPERATOR.md` and `FT-OPERATIONS.md` document the new openfree assignments and retirement note.
- Tests: updated the openfree target assertion and added a guard that no profile or roster references SubQ; 184 desk tests pass.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --openfree` shows `desk-backtester` and `desk-committee` targeting `opencode/deepseek-v4.1-flash-free#high`.
- Add `--apply` when ready to switch all six agents to the free OpenCode pool.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 184 passed.

**Files:** `desk\agent_health.py`, `desk\agent_models.json`, `tests\desk\test_agent_health.py`, `HANDOFF-NEW-OPERATOR.md`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-23 - BE lock slippage buffer and Trail armed label fix

**Project:** `freqtrade`
**When:** 2026-12-23 18:14 PST
**Summary:** The 0.5R breakeven lock now covers round-trip fees plus a 0.05% slippage cushion so a normal stop-market fill stays positive, and the dashboard no longer labels a BE-lock-only trade as trail-armed.

**Details:**
- `user_data/strategies/DeskStrategy.py`: added `be_slippage_buffer = 0.0005` and `be_lock_price()` so the 0.5R lock is `entry * (1 +/- (round_trip_fee + buffer))`. On XPL #17 that moves the BE stop from 0.02496351 to 0.02495102; with the observed 0.038% fill overshoot it stays net positive instead of -0.050R. The lock is capped just inside the 0.5R excursion (`0.5 * stop - 1e-5`) so a very tight stop cannot invert at arming and trigger immediately.
- Chose the flat 0.05% cushion over ATR-adaptive for now because observed stop-fill overshoot does not track ATR well (TRUMP #5: ATR 0.110%, overshoot 0.154%; XPL #17: ATR 0.284%, overshoot 0.038%). ATR-adaptive can be added later with a cap if more BE-lock fills show volatility scaling.
- `desk/dashboard_view.py`: extracted pure dashboard framing helpers so they can be tested without Streamlit or the bot API. `Trail armed` now uses only a stored `trail` event, ignoring freqtrade's `is_stop_loss_trailing` (set for any custom stop change, including BE lock). Closed trades with `trailing_stop_loss` and only a stored `be_lock` event display `BE lock (trailing_stop_loss)`.
- `dashboard.py`: imports the extracted view helpers; UI behavior is otherwise unchanged.
- Tests: updated the BE lock expectation, added short-side, tight-stop cap, XPL slippage regression and dashboard view tests.
- Requires a bot restart to load the strategy change; the dashboard needs a refresh/restart to load the module split.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q`
- Restart the desk bot when ready (`DeskStrategy` change), then confirm new `be_lock` stops include the 0.05% cushion.
- Refresh http://localhost:8510: a be_lock-only open trade shows `Trail armed` off and `fee_be_lock` ON; its closed row shows `BE lock (trailing_stop_loss)`.

**Files:** `user_data\strategies\DeskStrategy.py`, `desk\dashboard_view.py`, `dashboard.py`, `tests\desk\test_strategy.py`, `tests\desk\test_dashboard_view.py`, `STARTUP.md`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-23 - desk-trade-analysis skill: remember every analysis

**Project:** `freqtrade`
**When:** 2026-12-23 12:19 PST
**Summary:** The desk-trade-analysis skill now requires storing each analysis with the memory MCP after the report, so later sessions can recall past trade reviews.

**Details:**
- `.opencode/skills/desk-trade-analysis/SKILL.md`: added the rule at the end of the Output section - `remember` with project scope, `cwd` = the desk repo, tags like `freqtrade`, `desk`, `trade-review`.
- The memory write is the only write the skill performs; it still never authorizes a change to config, strategy, journal or state.

**Verify / operate:**
- Run `/desk-trades`: the report should be followed by a saved memory note in the project vault.

**Files:** `.opencode\skills\desk-trade-analysis\SKILL.md`, `CHANGELOG.md`

## 2026-12-23 - Dashboard open trades: Trail armed and fee_be_lock columns

**Project:** `freqtrade`
**When:** 2026-12-23 06:26 PST
**Summary:** The Open trades table now has two On/Off columns after Peak R - `Trail armed` and `fee_be_lock` - matching the paper trades tab in hyperliquid-bot's streamlit dashboard.

**Details:**
- `dashboard.py`: `_stop_armed()` reads `user_data/desk/stop_events.jsonl` and arms per trade id - `fee_be_lock` ON after a stored `be_lock` (or `trail`) event, `Trail armed` ON after a stored `trail` event or when the bot's `is_stop_loss_trailing` is set.
- Stored readings only: neither cell is recomputed from the live mark, so a price the engine has not written cannot flash an arm that then disappears (the reference dashboard's rule).
- Verified on a headless instance with the agent API: both columns present in the rendered app; open trade 13 (TRUMP short, only an `initial` stop event) shows off/off.
- No desk test covers the dashboard script; the desk suite is unchanged.

**Verify / operate:**
- Refresh http://localhost:8510 -> Open trades: the two columns appear after Peak R.
- An open trade that has written a `be_lock`/`trail` event to `stop_events.jsonl` shows ON in the matching column.

**Files:** `dashboard.py`, `CHANGELOG.md`

## 2026-12-22 - Hourly windows only open after the candle close

**Project:** `freqtrade`
**When:** 2026-12-22 19:19 PST
**Summary:** The hourly window was symmetric (+-7.5 min), so the :55 tick started a cycle whose scout read the still-forming 1h candle. Hourly events now match only after the close, and an early tick waits for it.

**Details:**
- Evidence: the last six hourly cycles all started at :55:15-:56:13 and scanned at :56:46-:58:06 - 2-3 minutes before the hour closed (`cycle/start` `window=hourly` entries).
- `desk/schedule.py`: `HOURLY_TOLERANCE_MINUTES = 12`; hourly events match only when `0 <= now - event <= 12 min` (market-anchored events keep the symmetric 7.5 min).
- `desk/__main__.py`: `_seconds_until_hourly()` and a wait in `schedule --run` - when the next hourly close is within `PRE_CLOSE_WAIT_SEC` (450s), it sleeps to just past the close before running, so the :55 tick starts the cycle at :01.
- Tests: 178 passed (4 new: no pre-close match, post-close grace, wait decision).

**Verify / operate:**
- Next hourly cycle: `cycle/start` should be at :01-:12, not :55, and the scan after it.
- `.\venv\Scripts\python.exe -m desk schedule --check --hourly` (exit 0 only in that band).

**Files:** `desk/schedule.py`, `desk/__main__.py`, `tests/desk/test_schedule.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-22 - Run tags, hourly windows experiment, and the disabled trigger hotlist

**Project:** `freqtrade`
**When:** 2026-12-22 10:35 PST
**Summary:** Three builds from the brainstorming session: cycles now record their source and window in the journal, the schedule can treat every hourly candle close as a window (experiment, on in the runner), and a deterministic 60s trigger script feeds a hotlist queue that cycles consume first with the fade off - disabled until the hourly experiment has been evaluated.

**Details:**
- Tags: `cycle/start` payload now carries `source` (`scheduled` from the runner scripts, `manual` by default) and `window` (the matched event label, set by `schedule --run`). The lock already carried the source.
- Hourly windows: `desk/schedule.py` `match_scan(..., hourly=True)` / `upcoming_events(..., hourly=True)` add an event at :01 UTC of every hour; market-anchored events still win when both fall in the 7.5-minute tolerance. CLI `schedule --hourly`; `scripts/run_desk_schedule.ps1` passes it, so the experiment is live on the next tick. Remove that flag to stop it.
- Trigger: `desk/trigger.py` polls the running bot's REST API (`FreqtradeAPI.candles` -> `/pair_candles`, no second Hyperliquid client), detects a 20-bar range breakout on 1.5x volume, and queues the suggestion in `user_data/desk/hotlist.json` (TTL 120 min, 6 max, 90 min per-pair cooldown, one entry per pair). `desk trigger --once|--watchlist --interval`. Refuses to run unless `DESK_TRIGGER_ENABLED=1`.
- Cycle side: `scan()` puts hotlist pairs first; the cycle journals `hotlist/consumed` and reviews those pairs with `fade=False` (the trigger already picked the side) so the entry tag records `fd=0`.
- Launcher `scripts/run_desk_trigger.ps1` exists but is not installed as a task - flip `DESK_TRIGGER_ENABLED` when the hourly experiment is evaluated.
- Tests: 175 passed (6 trigger tests, 2 orchestrator tests, hourly/tag schedule tests).

**Verify / operate:**
- Hourly experiment: `desk schedule --list --hourly` shows hourly entries; `cycle/start` payload shows the `window` used.
- Trigger switch: `desk trigger --once` prints "trigger loop disabled - set DESK_TRIGGER_ENABLED=1 to run" until the env var is set.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 175 passed.

**Files:** `desk/orchestrator.py`, `desk/schedule.py`, `desk/trigger.py`, `desk/ft_api.py`, `desk/__main__.py`, `scripts/run_desk_schedule.ps1`, `scripts/run_desk_trigger.ps1`, `tests/desk/test_trigger.py`, `tests/desk/test_schedule.py`, `tests/desk/test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-22 - Correction: the Desk_Cycle scheduled task DOES exist

**Project:** `freqtrade`
**When:** 2026-12-22 08:52 PST
**Summary:** Two earlier entries today said no Desk_Cycle task exists on BOT-HOUSE. That was wrong: a non-elevated query silently omitted it, and the elevated query plus the Task Scheduler GUI show it. It is registered as `\Desk_Cycle` since 2026-12-13.

**Details:**
- `schtasks /Query /TN "Desk_Cycle" /V /FO LIST` (elevated): runs as `c_sia`, every 15 minutes, action `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ...\scripts\run_desk_schedule.ps1 -Submit`, Interactive/Background logon, 3h limit.
- Why the searches missed it: `schtasks /Query` and `Get-ScheduledTask` in the non-elevated session did not list it (its security descriptor hides it there); the GUI summary and the elevated query do show it. Lesson: verify task existence from an elevated shell or the GUI, not a non-elevated CLI.
- This explains the 05:30 kickoff and the 07:22-07:25 attempt: the latter hit the 07:30 window while a manual terminal run held the cycle lock.
- The fixes made earlier today (window wait/retry in `desk schedule --run`, source logging, cycle lock) apply to this task as installed - no reinstall needed.
- Note: the task runs with `-Submit`, so scheduled cycles can submit agreed orders.

**Verify / operate:**
- Elevated: `schtasks /Query /TN "Desk_Cycle" /V /FO LIST` (look for `Task To Run` and `Repeat: Every: 15 Minute(s)`).
- GUI: `taskschd.msc` -> Task Scheduler Library -> Desk_Cycle -> Triggers / Actions tabs.

**Files:** `CHANGELOG.md`

## 2026-12-22 - Cycle source logged: scheduled vs manual runs

**Project:** `freqtrade`
**When:** 2026-12-22 08:06 PST
**Summary:** A desk cycle now records whether it was started by the scheduled runner or by hand, and a skipped cycle names the run that held the lock - so an overlap like the lost 07:30 window is readable from the journal instead of a mystery.

**Details:**
- `desk/orchestrator.py`: `run_source()` reads `DESK_RUN_SOURCE` (default `manual`); the lock file payload gains `source`, `cycle/start` payload gains `source`, and the skip reason becomes "another desk cycle is running (manual, pid 4242, started 07:25 local)" when the holder is readable.
- `scripts/run_desk_schedule.ps1` and `scripts/run_desk_cycle.ps1` set `DESK_RUN_SOURCE=scheduled` before invoking the desk.
- Context: the 07:30 window was lost because a manual terminal run held the lock; nothing in the journal said so. The operator confirmed the manual run.
- Also confirmed while investigating: no Desk_Cycle scheduled task exists on BOT-HOUSE (searched by task name and by task action); only Desk_HL_1m_Archive runs any desk script, so the "normal scheduled runs" are not Task Scheduler on this machine.
- Tests: 163 passed (2 new: skip names the manual holder, start records the source).

**Verify / operate:**
- Next manual run: `cycle/start` payload has `"source": "manual"`; a concurrent scheduled tick's skip entry names it.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 163 passed.

**Files:** `desk\orchestrator.py`, `scripts\run_desk_schedule.ps1`, `scripts\run_desk_cycle.ps1`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-22 - 07:30 window lost to a running cycle; runner now waits and retries

**Project:** `freqtrade`
**When:** 2026-12-22 07:51 PST
**Summary:** The 07:30 PST US post-open window produced no cycle. The only in-window tick (07:25) found the previous 26-minute cycle still holding the cycle lock, and the runner both crashed on the skip result and gave up; the next tick (07:40) was outside the window. `desk schedule --run` now waits for the running cycle and retries while the window is open.

**Details:**
- Evidence: cycle `12d0659a90c0` ran 14:59:32-15:26:04 UTC; at 15:25:25 UTC a second runner did `agent_health` then journaled `cycle/skipped (another desk cycle is running)`; nothing ran in the 15:30-15:37:30 window (the schedule matches within `TOLERANCE_MINUTES` = 7.5 of each event).
- Crash: the skipped result is `{"skipped": ..., "results": []}`, but the CLI printed `result["scanned"]` and raised KeyError, so the tick died instead of retrying.
- `desk/__main__.py`: `_cycle_locked()` (fresh lock only - a stale one does not count) and `_wait_for_lock()` (waits in `CYCLE_RETRY_SEC` = 60s steps only while the scan window is still open). `schedule --run` waits before `--ensure-agents` (so probes are not spent on a cycle that cannot start) and retries the cycle while it keeps coming back skipped. A final skip prints its reason and exits 1.
- Note: no Desk_Cycle scheduled task is installed on this machine (only Desk_HL_1m_Archive), so the 15-minute runner lives elsewhere or is started by hand; the fix is in the script it calls.
- Tests: 161 passed (3 new: free lock, window closes while waiting, sleeps until the lock frees).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk schedule --check` (exit 0 only inside a window).
- Next window with a long previous cycle: the runner should wait, then start, instead of losing the window.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 161 passed.

**Files:** `desk\__main__.py`, `tests\desk\test_schedule.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-21 - Target guard measures reward in the traded direction

**Project:** `freqtrade`
**When:** 2026-12-21 07:58 PST
**Summary:** The 1R target guard used the absolute distance from entry to target, so a target on the wrong side of the trade looked as good as one on the right side, and the fade's mirror of a sub-1R target passed the guard unchanged. It now uses the signed distance in the traded direction.

**Details:**
- `desk/orchestrator.py`: the reward is `(entry - target)` for a short and `(target - entry)` for a long. A target on the wrong side gives negative reward and is dropped as `target_too_close`; the fade mirrors the distance, so a sub-1R target is caught on the mirrored setup too.
- Found on the 07:26 PST cycle: the ZEC short targeted 616.8 against a 628.75 entry with a 2.9% stop, only 0.66R, but the fade flipped it to a long targeting 640.7 and the guard saw the same 0.66R as a pass.
- Tests: 158 passed (2 new: wrong-side target dropped with negative R, faded sub-1R target dropped). Two existing tests had their short targets on the wrong side and were corrected.

**Verify / operate:**
- Journal: a wrong-side or sub-1R target shows `skipped` / `target_too_close` with a negative or sub-1 `target_r`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 158 passed.

**Files:** `desk\orchestrator.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-21 - --nvidia technician: qwen4-35b-a3b out, super-vl-120b back

**Project:** `freqtrade`
**When:** 2026-12-21 06:21 PST
**Summary:** qwen4-35b-a3b blew the 360s attempt cap on its first technician cycle and the stage fell through to Gemini Flash, so the `--nvidia` technician goes back to `nemotron-3.5-super-vl-120b-a12b`.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` -> `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` (also the committee model). Applied to the live agent file.
- qwen4-35b-a3b stays out of the roster: removed 2026-12-19 for ~180s turns, retried 2026-12-21, timed out at 360s. It is not a usable technician model on this NIM account.
- super-vl measured ~127s per candidate in the 16:55 PST cycle - slower than nano-omni but inside the cap, and its setups did not show the broken geometry nano-omni produced.
- Tests: agent-health suite passed (12).

**Verify / operate:**
- Next cycle: technician entries should show `nemotron-3.5-super-vl-120b-a12b`.
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the plan.

**Files:** `desk\agent_health.py`, `.opencode\agents\desk-technician.md`, `CHANGELOG.md`

## 2026-12-21 - --nvidia technician trial: qwen4-35b-a3b

**Project:** `freqtrade`
**When:** 2026-12-21 06:07 PST
**Summary:** The `--nvidia` profile's technician is now `nvidia/qwen/qwen4-35b-a3b` for a trial, replacing `nemotron-3-nano-omni-30b-a3b-reasoning` after three of six technician setups in the 05:25 PST cycle had broken geometry (0.16% stop, target inside the entry zone, target on the wrong side of the trade).

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` -> `nvidia/qwen/qwen4-35b-a3b`. Applied to the live agent file.
- Context: qwen4-35b-a3b was removed from the rosters on 2026-12-19 for ~180s turns on NIM, so expect slower technician stages than nano-omni (36-122s). The point of the trial is setup quality, not speed.
- Revert: set the technician entry back to `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` and run `desk agent-check --nvidia --apply`.
- Tests: agent-health suite passed (12).

**Verify / operate:**
- Next cycle: technician journal entries should show `nvidia/qwen/qwen4-35b-a3b`, and the setups' stops and targets should be checked against the snapshot.
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the plan.

**Files:** `desk\agent_health.py`, `.opencode\agents\desk-technician.md`, `CHANGELOG.md`

## 2026-12-20 - Roster: Gemini 3.5 Flash-Lite ahead of Gemma 4 on technician and committee

**Project:** `freqtrade`
**When:** 2026-12-20 19:11 PST
**Summary:** The technician and committee fallback lists now try `google/gemini-3.5-flash-lite#high` before `google/gemma-4-26b-a4b-it`, so an exhausted OpenCode free pool falls to the fast model instead of Gemma's long reasoning turns.

**Details:**
- `desk/agent_models.json`: flash-lite inserted at the top of `desk-technician` and `desk-committee`; the comment records why.
- Trigger: cycle `83d0bccadfaf` (02:34-02:59 UTC) burned the free pool at 02:39 and every retry landed on Gemma, including a 361s technician call that was still discarded for gemini-flash. Flash-Lite answered the same cycle's sentiment calls in 7-44s.
- This changes the retry order only - the assigned model in each agent file is untouched, and `agent-check` still keeps a working current model.
- No test change: the roster order is data, not code.

**Verify / operate:**
- Next cycle after the pool runs out: the journal's `attempts` should show flash-lite before gemma.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 156 passed (unchanged).

**Files:** `desk\agent_models.json`, `CHANGELOG.md`

## 2026-12-20 - Handoff archive rebuilt and HANDOFF-NEW-OPERATOR.md refreshed

**Project:** `freqtrade`
**When:** 2026-12-20 18:37 PST
**Summary:** Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` from the current tree and refreshed the new-operator handoff doc for the current desk (guards, cycle lock, profiles, dashboard theme, 156 tests).

**Details:**
- Archive contents mirror the previous layout (desk package, docs, tests, scripts, agent files, DeskStrategy, watchlist) and now also include `desk/news.py`, `tests/desk/test_news.py`, `.opencode/commands/desk-trades.md`, `.opencode/skills/desk-trade-analysis/SKILL.md` and `.streamlit/config.toml` - 57 entries, no secrets, no trade DB, no journal or lock file.
- `HANDOFF-NEW-OPERATOR.md`: pipeline now shows the pre-entry guards and the deterministic execute step; the envelope includes per-side caps, R caps and the daily lock; the model section documents the `agent-check --openfree/--nvidia/--subscribed/--mixmodel` profiles instead of one stale table; new `DESK_*` overrides; dashboard tabs/theme; the cycle lock in the scheduled-cycle section; a 429 troubleshooting row; test counts 63 -> 156.
- Verified the staging tree programmatically for excluded state before zipping.

**Verify / operate:**
- Open the zip and check `desk-handoff/HANDOFF-NEW-OPERATOR.md` and `desk-handoff/desk/news.py` exist.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 156 passed.

**Files:** `HANDOFF-NEW-OPERATOR.md`, `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`

## 2026-12-20 - --nvidia technician back to nano-omni; super-vl kept as slow backup

**Project:** `freqtrade`
**When:** 2026-12-20 17:36 PST
**Summary:** The 16:55 PST scheduled cycle spent 12:42 in the technician stage (super-vl-120b, ~127s per candidate), so `--nvidia` puts the technician back on `nemotron-3-nano-omni-30b-a3b-reasoning`. super-vl stays on the committee and is now the last NVIDIA backup in the technician roster.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` -> `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`; committee keeps `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b`.
- `desk/agent_models.json`: added `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` late in `desk-technician` (after the opencode free models, before Grok). The comment marks it as known-working but slow (~2x nano-omni per call).
- Why: cycle `77585654481c` took 16:31 total with 12:42 in the technician; nano-omni measured 29-109s per candidate versus ~127s for super-vl.
- Applied to the live agent files. Tests: 156 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the plan; `--apply` writes it.
- The technician chain is now nano-omni first, super-vl near the end, Grok last.

**Files:** `desk\agent_health.py`, `desk\agent_models.json`, `CHANGELOG.md`

## 2026-12-20 - Cycle lock, backtest 429 retry, failed backtests journaled as errors

**Project:** `freqtrade`
**When:** 2026-12-20 15:20 PST
**Summary:** Two desk cycles ran at once (a Sunday-afternoon scheduled window and a manual run), doubling Hyperliquid /info traffic until the backtests died on HTTP 429. `desk cycle` now takes an exclusive lock, the freqtrade backtest retries a 429 with backoff, and a failed backtest is journaled as an error instead of a 0-trade drop.

**Details:**
- `desk/orchestrator.py`: `cycle()` acquires `user_data/desk/cycle.lock` (O_EXCL, holds pid + timestamp) and calls the old body as `_cycle()`; a second cycle journals `cycle/skipped` with the reason and returns without touching the agents. A lock older than `CYCLE_LOCK_STALE_SEC` (90 min) is treated as a crashed run and replaced.
- `desk/backtest.py`: the freqtrade subprocess is retried up to 3 times when the failure tail looks rate-limited (`_rate_limited`: 429 / rate limit / too many requests), waiting 30s then 90s. Other failures raise at once.
- `desk/__main__.py`: `desk backtest` catches `BacktestError` and prints `{"error": "..."}` (exit 1), so the agent can pass the real reason through.
- `desk/orchestrator.py` `review()`: a backtest JSON with an `error` key journals `backtest/error` and vetoes at the backtester stage - no more "dropped: only 0 trades" for a failed run.
- `.opencode/agents/desk-backtester.md`: return a printed error object verbatim, never zeroed metrics.
- Why: in the 22:59-23:10 UTC cycle (two overlapping cycles), ENA, TAO and ONDO backtests failed with 429 on `api.hyperliquid.xyz/info` and were recorded as low-sample drops.
- Tests: 156 passed (5 new: lock held skips, stale lock replaced, failed backtest is an error, 429 detection yes/no).

**Verify / operate:**
- Start a second cycle while one runs: it exits immediately and the journal shows `cycle/skipped (another desk cycle is running)`.
- Journal: a 429 backtest now shows `backtest/error` with the Hyperliquid detail.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 156 passed.

**Files:** `desk\orchestrator.py`, `desk\backtest.py`, `desk\__main__.py`, `.opencode\agents\desk-backtester.md`, `tests\desk\test_orchestrator.py`, `tests\desk\test_backtest.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-20 - --nvidia: super-vl-120b on technician and committee

**Project:** `freqtrade`
**When:** 2026-12-20 14:51 PST
**Summary:** The `--nvidia` profile now assigns `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` to the technician and the committee (it had been unassigned after the benchmark). Sentiment stays on nano-omni-reasoning.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` and `["desk-committee"]` -> `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b`.
- Measured earlier on the real technician prompt: 92s with a valid setup (nano-omni 49s, lightning 227s). The committee prompt is unmeasured for this model.
- Trial assignment - revert by editing the map back to `nemotron-3-nano-omni-30b-a3b-reasoning` and re-running `agent-check --nvidia --apply`.
- Applied to the live agent files.
- Tests: 151 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the plan.
- Watch the next cycles: technician drop rate, committee reason quality, and stage times in the journal.

**Files:** `desk\agent_health.py`, `CHANGELOG.md`

## 2026-12-20 - Target-R guard, committee evidence discipline, quoted news query

**Project:** `freqtrade`
**When:** 2026-12-20 14:45 PST
**Summary:** Cleanup of the issues found reviewing the NVIDIA-only cycle: `review()` drops a setup whose first target pays under 1R, the committee brief forbids overstated evidence and truncated JSON, and the Google News query quotes the ticker.

**Details:**
- `desk/orchestrator.py`: `MIN_TARGET_R = 1.0`; after the stop guards, the first target's distance from the entry reference (zone mid, else mark) must be at least the stop distance. Otherwise it journals `skipped/target_too_close` with target, R, reward and risk, and vetoes at `pre_entry`. Trigger: the SUPER long opened with a target about 0.19R from entry (target sat at the 24h low).
- `.opencode/agents/desk-committee.md`: evidence discipline rules - quote only the walk-forward verdict the backtest states ("mixed" is not "not fragile"), compare max drawdown with the equity envelope not the per-trade risk, and return at most 3 reasons under 200 characters each with the closing fields intact (a long reasons list truncated the XPL JSON at char 836 and failed the stage).
- `desk/news.py`: the Google News query quotes the ticker (`%22SUPER%22 crypto`) because unquoted queries match "super app" and "Super PAC". Residual: word-like tickers still pull some generic headlines, and the agent scores those 0.
- Tests: 151 passed (3 new: target 0.5R drops, target 2R proceeds, quoted query).

**Verify / operate:**
- Journal: `skipped` with status `target_too_close` and a reason like "first target X is 0.19R from entry ... below 1R".
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 151 passed.

**Files:** `desk\orchestrator.py`, `desk\news.py`, `.opencode\agents\desk-committee.md`, `tests\desk\test_orchestrator.py`, `tests\desk\test_news.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-20 - --nvidia executor moved off the dead minimax model

**Project:** `freqtrade`
**When:** 2026-12-20 13:57 PST
**Summary:** `nvidia/minimaxai/minimax-m3.1-flash` stopped answering (90s probe timeout, twice; it also timed out at 150s in the sentiment benchmark), so the `--nvidia` profile's executor is now `nvidia/thinkingmachines/inkling-2-mini`.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-executor"]` -> `nvidia/thinkingmachines/inkling-2-mini` (same model as the backtester; the executor is not invoked by the orchestrator - `execute()` is deterministic - but agent-check probes it, so it must be alive).
- Also probed `nvidia/nvidia/nemotron-3.5-bolt-e4b`: 90s timeout, offline - matches the earlier "catalog-listed but unusable" note.
- Applied to the live agent files.
- Tests: 148 passed.

**Verify / operate:**
- Probe any model: `.\venv\Scripts\python.exe -c "from desk.agent_health import probe_model; print(probe_model('nvidia/nvidia/nemotron-3.5-bolt-e4b', timeout=90))"`.
- Or raw: `opencode run -m <provider/model> --archived "Reply with the single word: ready"`; list with `opencode models`.

**Files:** `desk\agent_health.py`, `CHANGELOG.md`

## 2026-12-20 - Sentiment stage: the desk pre-fetches headlines, the agent only scores

**Project:** `freqtrade`
**When:** 2026-12-20 12:00 PST
**Summary:** The sentiment agent no longer browses RSS itself. `desk/news.py` pulls Google News for the coin plus CoinTelegraph and CoinDesk (coin-filtered), dedupes and caps the titles, and the orchestrator hands them to the agent with "do not fetch anything". That removes the multi-minute tool loop from the stage.

**Details:**
- `desk/news.py`: `parse_feed` (RSS and Atom titles), `fetch_headlines(pair)` - 6s timeout per feed, soft failures (a dead feed contributes nothing), max 12 headlines, general feeds keep only titles naming the coin.
- `desk/orchestrator.py`: the sentiment prompt carries the pre-fetched list and forbids fetching; the agent keeps its browser tools only as a fallback for standalone runs.
- `.opencode/agents/desk-sentiment.md`: rule to score provided headlines without fetching.
- Why: the observed sentiment stage cost 591s over 6 candidates, one ARB run alone 223s (lightning kept deciding to fetch more feeds despite the 3-fetch budget).
- Benchmark after the change (same ARB prompt, headlines pre-fetched, no tools, 150s cap): nano-omni-reasoning **28s** with clean JSON, lightning 71s, laguna-xs-2.1 146s (fenced JSON - contract break), minimax-m3.1-flash timed out. Lightning itself fell from 185s to 71s just by losing the tool loop.
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-sentiment"]` -> `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` (the 28s winner), applied to the live agent files.
- Tests: 148 passed (5 new: RSS/Atom parsing, broken XML, filtering/dedupe/cap, total failure, prompt contents).

**Verify / operate:**
- Next cycle journal: the sentiment entry's model output should quote the pre-fetched headlines; the prompt no longer offers a research loop.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 148 passed.

**Files:** `desk\news.py`, `desk\orchestrator.py`, `.opencode\agents\desk-sentiment.md`, `tests\desk\test_news.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-20 - Pre-entry noise guard: drops stops under 0.25 ATR

**Project:** `freqtrade`
**When:** 2026-12-20 10:49 PST
**Summary:** `review()` now drops a technician setup whose stop sits closer than 0.25 of the 1h ATR. Such a stop is inside normal candle noise, so it would be hit by wiggle rather than by the setup being wrong - and the drop happens before backtest, sentiment and committee spend calls on it.

**Details:**
- `desk/orchestrator.py`: `MIN_STOP_ATR = 0.25`; after the fade (and the side-slot pre-check) the snapshot's `atr` is compared with `stop_distance * entry reference` (zone mid, else mark). Under the threshold it journals `skipped/stop_too_tight` with the stop price, ATR, ratio and zone, and returns a veto at `pre_entry`.
- Trigger: nano-omni's TAO short at 2026-12-20 accepted a `stop_distance` of 0.0005 (0.05%, about 0.05 ATR) and argued a 20:1 R:R. The committee vetoed it, but every later agent had already run.
- The guard fails open when the snapshot has no ATR (e.g. a synthetic test or missing archive), like the other pre-entry checks.
- Docs: the review pipeline comment in `FT-OPERATIONS.md`.
- Tests: 143 passed (2 new: a 0.2 ATR stop drops, a 0.26 ATR stop proceeds).

**Verify / operate:**
- Journal: a `skipped` entry with status `stop_too_tight` and a reason like "stop 0.0861 (0.05%) is 0.05 ATR, below 0.25 ATR - noise would stop it out".
- Dashboard (8510) -> Desk journal: `Decision: SKIPPED at pre-entry - ...`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 143 passed.

**Files:** `desk\orchestrator.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-20 - --nvidia technician benchmark: nano-omni-reasoning wins at 49s

**Project:** `freqtrade`
**When:** 2026-12-20 10:26 PST
**Summary:** Benchmarked the remaining NVIDIA chat models on a real technician prompt. `nemotron-3-nano-omni-30b-a3b-reasoning` answered in 49s and `nemotron-3.5-super-vl-120b-a12b` in 92s, both beating lightning (227s) and Inkling 2 Small (397s). The `--nvidia` technician is now nano-omni-reasoning.

**Details:**
- Method: same APT short snapshot + risk envelope prompt the review sends, `AgentRunner` with archived sessions, 300s cap, one run per model. Measured wall time and validity of the returned JSON.
- Ranking so far: nano-omni-reasoning 49s, super-vl-120b 92s, lightning 227s, inkling-2-small 397s.
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` -> `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` (also the committee model - reuse is fine). Applied to the live agent files.
- n=1 per model: the timings are solid enough to rank speed, but setup quality is not evaluated. nano-omni returned a 0.33% stop, tighter than the 1.8% the others read - worth a glance on its next few live setups.
- Tests: 141 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the plan.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 141 passed.

**Files:** `desk\agent_health.py`, `CHANGELOG.md`

## 2026-12-20 - --nvidia profile: Inkling 2 Small replaced by Nemotron 3.5 Lightning

**Project:** `freqtrade`
**When:** 2026-12-20 10:18 PST
**Summary:** Inkling 2 Small took 397 seconds on its one real technician run and the stage timed out into Gemma 4 mid-response. The `--nvidia` profile now assigns the technician `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`, measured at 227s on the same kind of prompt.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]["desk-technician"]` changed from `nvidia/thinkingmachines/inkling-2-small` to `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` (lightning also serves sentiment - reuse is fine).
- Measured with a real technician prompt (APT short snapshot + envelope, archived session, 300s cap): lightning answered in 227s with a valid JSON setup; inkling's real-cycle session took 397s for 309 output tokens (from `opencode.db` `session_v2`).
- Reasoning variants do not help speed: `#high`/`#max` mean more reasoning tokens, i.e. slower, not faster.
- All other NVIDIA chat models still have only trivial-prompt probes; lightning is the fastest measured on real work so far.
- Tests: 141 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the new plan; `--apply` writes it.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 141 passed.

**Files:** `desk\agent_health.py`, `CHANGELOG.md`

## 2026-12-20 - Dashboard pinned to the dark theme (white tables in dark mode)

**Project:** `freqtrade`
**When:** 2026-12-20 09:47 PST
**Summary:** The dataframes showed bright white cells while the page looked dark. The app was still resolving to Streamlit's light theme (the darkness came from the browser/system forcing dark on the page), and the dataframe grid paints its cells from the app theme - so it stayed white. `.streamlit/config.toml` now pins `base = "dark"` and the tables render dark.

**Details:**
- `.streamlit/config.toml`: `[theme] base = "dark"` added next to `baseFontSize = 20`.
- Diagnosis: reproduced the app with an explicit dark theme (`streamlit run ... --theme.base=dark`); the dataframe canvas sampled as rgb(23,22,20) - i.e. a real dark theme already renders the grid dark. On the running 8510 instance the theme was light (`stApp` background white, `stActiveTheme` preference "System"), so the visible darkness was browser-forced and the canvas kept light colors.
- After the change, the running 8510 instance reloaded the config on refresh and sampled dark on both the grid header and cells.
- Side effect: appearance is now locked to dark (Streamlit hides the light/dark toggle when `[theme]` has no light/dark sections). Remove `base = "dark"` to unlock it.
- Verified in the in-app browser against the running instance; the temporary 8766 test server was stopped.

**Verify / operate:**
- Refresh http://localhost:8510 - page and tables should both be dark.
- Tune size in `.streamlit\config.toml` (`baseFontSize`), theme in the same file.

**Files:** `.streamlit\config.toml`, `CHANGELOG.md`

## 2026-12-20 - Dashboard fonts enlarged for readability

**Project:** `freqtrade`
**When:** 2026-12-20 09:36 PST
**Summary:** The desk dashboard (port 8510) was hard to read at 100% browser zoom because its own CSS shrank the text below Streamlit's defaults (body 14px, captions 0.78rem, dataframes 0.82rem). The shrink rules are gone and the theme now uses a 20px base font, so every element scales up.

**Details:**
- New `.streamlit/config.toml` with `[theme] baseFontSize = 20` (Streamlit's default is 16). This is the supported way to scale headings, widgets, metrics, captions and tabs together; adjust that one number to taste.
- `dashboard.py`: removed the `<style>` block's `html, body ... font-size: 14px`, the `h1`/`h2`/`h3` overrides, the metric value clamp and the caption shrink. Kept a single dataframe rule (`font-size: 1rem`) because the grid renders on a canvas that does not always follow the theme base size.
- Verified on a headless instance with the Streamlit agent API (`--server.enableAgentApi=true`, port 8765): app status ready, no exception element, clean console. The instance was stopped afterwards.
- The dashboard already running on port 8510 picks the change up on its next rerun/page refresh.

**Verify / operate:**
- Refresh http://localhost:8510 - all text should be visibly larger.
- If the theme does not apply, restart: `.\venv\Scripts\streamlit.exe run dashboard.py --server.port 8510`.
- Tune the size in `.streamlit\config.toml` (`baseFontSize`).

**Files:** `.streamlit\config.toml`, `dashboard.py`, `CHANGELOG.md`

## 2026-12-20 - --nvidia profile: replace the degraded Nemotron 3 Ultra

**Project:** `freqtrade`
**When:** 2026-12-20 08:35 PST
**Summary:** `nvidia/nvidia/nemotron-3-ultra-550b-a55b` fails on every call with "DEGRADED function cannot be invoked", so the `--nvidia` profile now uses `nvidia/thinkingmachines/inkling-2-small` for the technician and `nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` for the committee.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]` technician and committee entries changed; the other four stay (laguna, inkling-2-mini, lightning, minimax).
- The DEGRADED error is provider-side (the function id is registered but cannot be invoked) - nothing local to fix, so the model was swapped out.
- Probed the remaining NVIDIA chat models with the desk's own `probe_model` ("Reply with the single word: ready", 90s cap): nemotron-3-nano-omni-30b-a3b-reasoning ok in 3s, inkling-2-small ok in 6s, nemotron-3.5-super-vl-120b-a12b ok in 2s, qwen4-35b-a3b ok in 18s. Chose inkling-2-small for the technician (inkling family already serves the backtester) and the reasoning model for the committee (judgment).
- Still unusable from earlier notes: kimi-k3.1-pro, glm-5.3-flash, step-5-preview, nemotron-3.5-bolt-e4b (timeouts), and now nemotron-3-ultra (degraded).
- Tests: 141 passed.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the new plan; `--apply` writes it.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 141 passed.

**Files:** `desk\agent_health.py`, `CHANGELOG.md`

## 2026-12-20 - agent-check --nvidia profile (NVIDIA NIM free models only)

**Project:** `freqtrade`
**When:** 2026-12-20 07:45 PST
**Summary:** `desk agent-check` gained `--nvidia`, a profile that points every desk agent at an NVIDIA NIM model - useful when the OpenCode free pool is exhausted or the Grok subscription is rate-limited and the desk should keep running on the free NIM tier.

**Details:**
- `desk/agent_health.py`: `PROFILES["nvidia"]` map - scout `nvidia/poolside/laguna-xs-2.1`, technician `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, backtester `nvidia/thinkingmachines/inkling-2-mini`, sentiment `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b`, committee `nvidia/nvidia/nemotron-3-ultra-550b-a55b`, executor `nvidia/minimaxai/minimax-m3.1-flash`.
- Why these: laguna, inkling and minimax already serve the scout, backtester and executor in the roster (proven usable); ultra is the strongest reasoning model in the catalog for technician/committee; lightning is the fast one for sentiment. `kimi-k3.1-pro` is catalog-listed but unusable here (timeouts), so it is not used.
- `desk/__main__.py`: `--nvidia` joins the mutually exclusive profile group (`--subscribed/--openfree/--nvidia/--mixmodel`); without `--apply` it only reports.
- NIM is free but capped at 40 RPM for the account; the desk is sequential, so a cycle stays well under it.
- Tests: 141 passed (1 new).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --nvidia` shows the planned assignments; add `--apply` to write them.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 141 passed.

**Files:** `desk\agent_health.py`, `desk\__main__.py`, `tests\desk\test_agent_health.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-20 - Agent attempt timeout raised to 360s

**Project:** `freqtrade`
**When:** 2026-12-20 06:58 PST
**Summary:** The per-attempt agent timeout is back to 360 seconds (from 180), so Grok 4.7 and the other desk models get time to finish a long technician/committee response before the orchestrator retries the stage on another model.

**Details:**
- `desk/config.py`: `agent_attempt_timeout_sec` default 180 -> 360 (`DESK_AGENT_ATTEMPT_TIMEOUT_SEC` still overrides it).
- Why: watching the cycles, a technician attempt was still streaming its answer when the 180s cap fired and the retry started the next roster model (Gemma 4 / Gemini) on the same pair - the handoff looked like one model interrupting another. Successful calls have taken up to ~140s and long reasoning calls take more.
- Caveat: the timeout is not a cure for the overlap itself. The generation runs in the shared OpenCode service, so the process-tree kill cannot stop it; a retry after a timeout can still run beside a late-finishing response. `--standalone` on the agent call (private server in the killed tree) would close that, still pending an operator decision.
- Tests: 140 passed (no test pinned the old default).

**Verify / operate:**
- Journal `cycle/start` payload now records `agent_attempt_timeout_sec: 360`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 140 passed.

**Files:** `desk\config.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Directional slot pre-check drops a candidate before the expensive agents

**Project:** `freqtrade`
**When:** 2026-12-19 21:30 PST
**Summary:** A review now checks the open book right after the technician (and the fade): when that side's position slots are already full, the candidate is skipped at pre-entry instead of spending backtest, sentiment and committee calls only for the risk guard to reject it at the end.

**Details:**
- `desk/orchestrator.py` `review()`: after the technician validates and the fade resolves the side actually traded, `side_counts(account_trades())` is compared with `RiskEnvelope.max_positions_per_side` (2 by default). On a full side it journals `skipped/side_slots_full` with the reason and open long/short counts, and returns a veto at `pre_entry`.
- The check runs after the fade on purpose: a technician `long` that the desk fades to `short` is measured against the short slots, not the long ones.
- The existing risk guard in `execute()` is unchanged - this is only an early exit, so a race between the check and the submit is still caught by the guard.
- No API client (e.g. `desk review` without the bot running) means no block, same fail-open behavior as the rest of the account checks.
- The dashboard brief already renders `skipped` entries: it now shows `Decision: SKIPPED at pre-entry - short slots full (2/2)`.
- Tests: 140 passed (3 new: full side drops, faded side counted, a side with room proceeds).

**Verify / operate:**
- Next cycle with a full side: the journal gets a `skipped` entry with status `side_slots_full`; the Desk journal tab shows the SKIPPED line; no backtest/sentiment/committee entries for that candidate.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 140 passed.

**Files:** `desk\orchestrator.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Entry tag records whether the trade was faded (fd=0|1)

**Project:** `freqtrade`
**When:** 2026-12-19 20:22 PST
**Summary:** The desk entry tag now ends with `:fd=<0|1>`, so every new trade stores on itself whether the fade was in effect when it was opened - the metric the epoch analysis needs to separate faded from anti-fade trades.

**Details:**
- `desk/orchestrator.py`: `execute()` takes `faded` and builds `desk:<cycle_id>:sl=<distance>:fd=1` when the fade flipped the setup, `fd=0` when the technician's own side was traded (fade disabled or not flipped). The call site passes `technician.get("faded")`.
- Context: the 04:07 UTC cycle ran with `fade_setups=false` (FIL trade 4 and TRUMP trade 5 were anti-fade), while SOL/TAO were faded - without the tag those eras blend in the closed-trade sample.
- Old trades keep their tags without `fd` - the analysis skill treats a missing segment as unknown, not as `fd=0`.
- `stop_from_tag` (strategy and dashboard) is unaffected - it still picks the `sl=` segment.
- Updated the desk-trade-analysis skill doc. Tests: 137 passed (1 new).

**Verify / operate:**
- Next desk trade's `enter_tag` in `tradesv3.dryrun.sqlite` should end with `:fd=0` or `:fd=1`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 137 passed.

**Files:** `desk\orchestrator.py`, `tests\desk\test_orchestrator.py`, `.opencode\skills\desk-trade-analysis\SKILL.md`, `CHANGELOG.md`

## 2026-12-19 - In-flight desk cycles read PENDING instead of "?"

**Project:** `freqtrade`
**When:** 2026-12-19 20:19 PST
**Summary:** The Desk journal tab showed a generic "?" for a cycle that was still running (seen on FIL while the committee was answering: technician/backtest/sentiment done, committee entry not yet written). It now reads PENDING with the last stage seen, e.g. "PENDING at the committee stage".

**Details:**
- `desk/report.py`: `latest_cycle` records `last_stage` (the last journal stage in the cycle) and `format_brief` prints `Decision: PENDING at the <stage> stage` when no decision exists yet; decided rows also fall back to `last_stage` instead of `?`.
- `dashboard.py`: the expander label fallback is `pending` instead of `?`.
- Context: the FIL cycle at 04:12 UTC showed "?" for about a second between `committee/ok` and `committee/agree`; the trade then opened normally (trade 4, FIL short 0.45094, 3x).
- Tests: 136 passed (1 new).

**Verify / operate:**
- Refresh the dashboard (8510) -> Desk journal: an in-flight row should read PENDING, not ?.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 136 passed.

**Files:** `desk\report.py`, `dashboard.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-19 - Epoch 001 card opens the fade-edge forward sample

**Project:** `freqtrade`
**When:** 2026-12-19 20:03 PST
**Summary:** Saved `user_data/desk/epochs/epoch-001.md` - the pre-registered review card for the fade edge: metrics in R, fixed decision thresholds, review at 100 valid closed trades (or 6 weeks), and the rule that any knob change resets the count.

**Details:**
- Purpose: decide the metrics before the epoch ends so a bad sample cannot be excused and a lucky one cannot be over-read. Baseline at open is n=2 (SOL and TAO short trail wins).
- Decision rules: PF >= 1.2 and expectancy > +0.1R -> keep (maybe size up); PF 1.0-1.2 -> keep, no sizing change; PF < 1.0 -> revert the fade or pause.
- 1R always comes from the `sl=` enter tag; force_exit test trades are excluded.
- Bug passes stay continuous per trade; the card is only read once, at review, via `/desk-trades`.

**Verify / operate:**
- Open `user_data/desk/epochs/epoch-001.md`; status should be OPEN.
- At review time: `/desk-trades` in a new chat session, then fill the metrics table and pick a decision.

**Files:** `user_data\desk\epochs\epoch-001.md`, `CHANGELOG.md`

## 2026-12-19 - Slash command /desk-trades for the trade-analysis skill

**Project:** `freqtrade`
**When:** 2026-12-19 19:54 PST
**Summary:** Added `.opencode/commands/desk-trades.md`, so the desk trade review is invokable with a slash command (`/desk-trades`) like the other bots' commands - the skill alone is only loadable by the agent, never by the user.

**Details:**
- Skills (`.opencode/skills/*/SKILL.md`) are not slash entries; slash entries come from command files (`.opencode/commands/*.md`). Other projects had commands, this one only had the skill - hence "desk-trade-analysis doesn't show up with a forward slash".
- The command loads the `desk-trade-analysis` skill, forwards `$ARGUMENTS` (window, pair, side, since-stamp) and keeps the skill's report-only contract: no edits, no restarts, no changelog entry.

**Verify / operate:**
- Start a new chat session (commands load at session start) and type `/desk-trades` - it should appear with the description "Review closed desk trades - report only, never change knobs".
- Example: `/desk-trades last 100 closed trades` or `/desk-trades pair SOL/USDC:USDC`.

**Files:** `.opencode\commands\desk-trades.md`, `CHANGELOG.md`

## 2026-12-19 - Desk briefs explain pre-entry skips and technician errors

**Project:** `freqtrade`
**When:** 2026-12-19 19:26 PST
**Summary:** The "?" rows in the Desk journal tab (TRUMP and FIL shorts) were mark-through-stop skips, not technician drops - `latest_cycle` ignored `skipped` entries, so the brief had no decision to show. It now reconstructs skips with their reason, technician errors and cycle errors, and the dashboard label says SKIPPED/ERROR instead of "?".

**Details:**
- `desk/report.py`: `latest_cycle` captures skipped entries (`mark_through_stop` with the mark/zone/stop numbers, or the generic reason), technician error entries and cycle error entries; `format_brief` renders `Decision: SKIPPED at pre-entry - mark 10.1 already through the stop (...)`, plus the Error line for failed stages.
- `dashboard.py`: the expander label falls back to `skipped`/`error` before `?`.
- Context: FIL's earlier technician drop already showed its rationale ("A fresh short at 0.4539 chases price at its 24h low..."); both "?" rows were skips at 03:07 UTC.
- Tests: 135 passed (1 new).

**Verify / operate:**
- Refresh the dashboard (8510) -> Desk journal: the TRUMP/FIL rows should read SKIPPED with the mark/zone/stop numbers.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 135 passed.

**Files:** `desk\report.py`, `dashboard.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-19 - Open Trades table shows R now, Peak R and Stop R

**Project:** `freqtrade`
**When:** 2026-12-19 18:25 PST
**Summary:** The dashboard's Open Trades table now carries the same R numbers the strategy manages on: R at the live mark, peak R (best excursion), and where the resting stop sits in R (1.0 initial, ~0 breakeven, >1 locked profit).

**Details:**
- `dashboard.py`: `_stop_from_tag` parses `sl=` from the enter tag; `_r_metrics` computes R now / Peak R / Stop R from `open_rate`, `current_rate`, `max_rate`/`min_rate` and `stop_loss_abs`, falling back to `initial_stop_loss_abs` when the tag is absent. The R columns get the signed coloring.
- The risk unit always comes from the entry tag (initial risk), so the numbers stay correct after the stop ratchets - an R based on the current stop distance would understate risk once the stop moves.
- Inspired by hyperliquid-bot's `streamlit_dashboard` (Open R / Peak R columns).
- Tests: 134 passed (desk suite); dashboard syntax checked - Streamlit reloads it on save.

**Verify / operate:**
- Refresh the dashboard (8510): Open trades should show Stop R, R now and Peak R per position.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 134 passed.

**Files:** `dashboard.py`, `CHANGELOG.md`

## 2026-12-19 - Close sync events in the journal briefs

**Project:** `freqtrade`
**When:** 2026-12-19 17:22 PST
**Summary:** Exits now show in the dashboard briefs with their reason and P/L. `latest_cycle` collects `close` journal entries (written by `sync_closes`) and `format_brief` renders them: a cycle that only synced a close gets its own compact brief, and a review cycle shows its closes underneath.

**Details:**
- `desk/report.py`: each close renders as `CLOSED <pair> <side>: <reason>  P/L +X.XX USDC (+Y.YY%)  funding Z`, followed by the open -> close rate path and the close date.
- `cycle_reviews` now includes cycles that only have close events, so an exit is never invisible just because no candidate was reviewed in that cycle.
- No dashboard change needed - it already renders `cycle_reviews` through `format_brief`.
- Tests: 134 passed (2 new).

**Verify / operate:**
- Dashboard (8510) -> Desk journal: closed trades appear with reason and P/L.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 134 passed.

**Files:** `desk\report.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-19 - Briefs show the execution outcome (the executor blind spot)

**Project:** `freqtrade`
**When:** 2026-12-19 17:19 PST
**Summary:** The desk-executor never shows a session in the sidebar because it is not an agent in the trading path: `execute()` submits through the Freqtrade REST API directly (deterministic, never retried) and journals it as `execute/submitted`. The dashboard briefs also ignored `risk` and `execute` journal entries, so an agreed setup's fate was invisible. Briefs now end with an Execution line.

**Details:**
- `desk/report.py`: `latest_cycle` captures risk (status, decision, reason) and execute (status, trade id); `format_brief` appends `Execution: SUBMITTED trade N (margin X, Yx)`, `Execution: RISK REJECTED - <violations>`, `Execution: BLOCKED - <reason>` or `Execution: approved, not submitted`.
- Confirmed by grep: `desk-executor` appears only in `agent_models.json` and the agent-check profiles - the orchestrator never invokes it.
- Example now visible: the XPL agreement was risk-rejected with "short position cap reached (2/2)" instead of silently disappearing.
- Tests: 132 passed (3 new).

**Verify / operate:**
- Open the dashboard (8510) -> Desk journal: an agreed review now shows its execution outcome.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 132 passed.

**Files:** `desk\report.py`, `tests\desk\test_report.py`, `CHANGELOG.md`

## 2026-12-19 - Timed-out agent attempts now kill their whole process tree

**Project:** `freqtrade`
**When:** 2026-12-19 16:17 PST
**Summary:** Model handoffs during one stage looked like three models working at once (Grok overlapped Gemma overlapped Gemini). On Windows the timeout killed only the `opencode-cli.exe` launcher while its worker kept running, so the retry overlapped the previous model's session - burning quota twice - and a late-but-valid result (a Grok technician setup) was never collected. `AgentRunner` now kills the whole tree on timeout.

**Details:**
- `desk/agent_runner.py`: switched from `subprocess.run` to `Popen` + `communicate(timeout=...)`; on `TimeoutExpired` it runs `taskkill /PID <pid> /T /F` on Windows (or `proc.kill()` elsewhere), reaps the process and raises `AgentError`.
- A timed-out attempt still counts as failed - a late result is not rescued - but no two models run at once anymore.
- If a technician attempt times out with valid output in its session, re-run the review for that pair, or save the setup and run `desk backtest --setup`.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 129 passed (new test asserts a sleeping child is stopped well before its own runtime).
- Watch the next cycle's `[desk]` lines: model changes within a stage should now be strictly sequential.

**Files:** `desk\agent_runner.py`, `tests\desk\test_agent_runner.py`, `CHANGELOG.md`

## 2026-12-19 - Tier 1 + Tier 2 management, portfolio risk, and the analysis skill

**Project:** `freqtrade`
**When:** 2026-12-19 15:28 PST
**Summary:** Borrowed the strongest deterministic logic from live_engine, swing_engine and brk-out-bot. DeskStrategy now has time stops, an ATR-adaptive trail, a 1R scale-out, guarded early exits, a max-loss backstop and richer stop events (event type, MAE, ATR). The risk guard enforces a persisted daily-loss lock and residual-R portfolio caps (total and per side), and a per pair+side loss cooldown runs before submit. Cycles isolate candidate exceptions, sync closed trades into the journal and snapshot every opened trade's decision context. A desk-trade-analysis skill was added.

**Details:**
- `DeskStrategy`: stale exit (>=90 min, peak <0.25R), max-hold (>=48h, peak <0.5R), signal flip (5m EMA9/21 against, R<0.25, peak<0.7), BTC reversion (1h move 1.5% against, held >=120 min, R<-0.15, peak<0.7), max-loss backstop at -1.2R, 50% scale-out at 1R once (position_adjustment_enable), trail distance = max(0.45% of peak, 1.0 x ATR), BE floor after a scale-out, and `stop_events.jsonl` rows now carry event type (initial/be_lock/trail), `mae_r` and `atr`.
- `desk/risk.py`: `OrderPlan` gains `open_r`/`side_r`/`daily_locked`; `RiskEnvelope` gains `max_open_r` 8 and `max_correlated_r` 4; each has an explicit violation.
- `desk/state.py`: persisted `desk_state.json` - UTC day baseline, sticky daily lock, one-shot resume request. New env: `DESK_MAX_DAILY_LOSS` (3%), `DESK_MAX_OPEN_R` (8), `DESK_MAX_CORRELATED_R` (4), `DESK_LOSS_COOLDOWN_MINUTES` (60).
- `desk/orchestrator.py`: mark-through-stop pre-entry skip; loss cooldown check before submit; `residual_r` (1R fresh, 0.5R after a scale-out); per-candidate try/except so one bad candidate cannot stop the cycle; `sync_closes` journals each new closed trade once; `trade_context` snapshot on every submit; `cycle/start` records the daily-loss and cooldown knobs.
- `.opencode/skills/desk-trade-analysis/SKILL.md`: report-only closed-trade review adapted from the hyperliquid-bot and brk-out-bot trade-analysis skills to the desk's DB, journal, stop events and state.
- Stop-event classification is peak-based, so after a restart the first row is still labeled correctly (`initial`/`be_lock`/`trail`) even though the previous stop is unknown.
- Not copied: fee double-charging, non-atomic state writes, silent corrupt-state reset, and realized-only drawdown (kept as a documented caveat of the daily lock).
- Requires a bot restart for the strategy changes.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 128 passed.
- After a trade: `Get-Content user_data\desk\stop_events.jsonl` shows event/mae_r/atr; `user_data\desk\desk_state.json` shows the daily baseline.

**Files:** `user_data\strategies\DeskStrategy.py`, `desk\risk.py`, `desk\state.py`, `desk\config.py`, `desk\orchestrator.py`, `.opencode\skills\desk-trade-analysis\SKILL.md`, `tests\desk\test_strategy.py`, `tests\desk\test_risk.py`, `tests\desk\test_state.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Closed-trade forensics: stop-event history and decision provenance

**Project:** `freqtrade`
**When:** 2026-12-19 15:07 PST
**Summary:** Audited what survives a trade for later analysis. Freqtrade already persists entry/exit rates (requested vs actual), fees, funding, liquidation price, MFE/MAE (`max_rate`/`min_rate`), the latest stop and every order row, and the desk journal keeps every agent output and decision. What was being discarded: the stop-management path (only the latest stop survives), the faded setup actually traded, the per-cycle config snapshot, and the account state the committee saw. Those are now persisted.

**Details:**
- `DeskStrategy`: every material stop change is appended to `user_data/desk/stop_events.jsonl` (ts, trade_id, pair, side, open/current rate, peak_r, r_now, prev_stop, stop), deduplicated, skipped in backtest runmode, wrapped so logging can never break trading.
- `desk/orchestrator.py`: journals `cycle/start` with the effective knobs (fade flag, limits, envelope, attempt caps), `fade/applied` with the original side and the faded setup, and the committee decision payload now includes the account snapshot (equity, positions, long/short split, margin).
- Confirmed from the trade DB schema: `trades` keeps 51 columns including `max_rate`/`min_rate`, `initial_stop_loss`, `stop_loss`, `is_stop_loss_trailing`, `funding_fees`, `liquidation_price`, `open_rate_requested`, `exit_reason`, `enter_tag`; `orders` keeps per-order `stop_price`, `price`, `average`, `filled` and order dates.
- Requires a bot restart to load the strategy change.

**Verify / operate:**
- After the next desk trade: `Get-Content user_data\desk\stop_events.jsonl` should grow as the stop moves; the journal should show `cycle/start` and `fade/applied` entries.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 116 passed.

**Files:** `user_data\strategies\DeskStrategy.py`, `desk\orchestrator.py`, `tests\desk\test_strategy.py`, `tests\desk\test_orchestrator.py`, `CHANGELOG.md`

## 2026-12-19 - agent-check profiles: --subscribed, --openfree, --mixmodel

**Project:** `freqtrade`
**When:** 2026-12-19 14:44 PST
**Summary:** `desk agent-check` can now reassign every desk agent in one move: `--subscribed` puts the appropriate Grok Build model on each agent, `--openfree` puts the appropriate OpenCode free model (useful after the ~00:00 UTC / 16:00 Pacific pool reset), and `--mixmodel` restores each roster's first preference (the current mixed lineup). Without `--apply` a profile only reports what it would set.

**Details:**
- `desk/agent_health.py`: `PROFILES` map (subscribed/openfree per agent) and `apply_profile(name, apply=)`; mixmodel reads the first entry of each roster.
- `desk/__main__.py`: mutually exclusive `--subscribed/--openfree/--mixmodel` on `agent-check`, with plain text or `--json` output.
- Grok assignments: scout/backtester `grok-4.3#low`, technician `grok-4.7#high`, sentiment/executor `grok-4.7#medium`, committee `grok-4.7#xhigh`. OpenCode free: scout/executor `nemotron-3.5-lightning-free`, technician/sentiment `muse-ember-1.1-free#max`, backtester/committee `subq-savant-1.4-free#max`.
- Timeout advice from the same discussion: do not lower the 180s attempt cap to 60s - successful calls took up to 140s, so 60s would kill working calls; 120s via `DESK_AGENT_ATTEMPT_TIMEOUT_SEC` is the reasonable trim.
- Profiles with `--apply` journal an `agent_health` entry (tagged with the profile name), so the dashboard Agents tab reflects them.
- Tests: 115 passed (3 new).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check --openfree` shows the planned assignments; add `--apply` to write them.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 115 passed.

**Files:** `desk\agent_health.py`, `desk\__main__.py`, `tests\desk\test_agent_health.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - R-based trade management in DeskStrategy (BE lock, trail, 7R TP)

**Project:** `freqtrade`
**When:** 2026-12-19 13:53 PST
**Summary:** Ported the hyperliquid-bot exit recipe into DeskStrategy: the stop locks breakeven plus round-trip fees at 0.5R of peak profit, a 0.45% trailing stop takes over at 0.7R, and 7R is a hard take-profit. Exits are now market orders so a managed exit cannot linger unfilled.

**Details:**
- R = `open_rate * stop_distance` from the entry tag. Peak R uses `trade.max_rate`/`min_rate`, so a pullback still respects a stop that was trailed earlier.
- The trail is clamped to the current mark (never ratchets through it) - the same guard as hyperliquid-bot's `update_r_trailing_stop`, and the R unit always comes from the original stop, not from a moved one.
- `custom_exit` returns `desk_tp_7R` at 7R; `order_types.exit` is now `market` (a limit TP may never fill).
- Not implemented: the "let the trail run unless breakout" exception - the strategy has no breakout classification yet, so 7R is always the backstop.
- This runs inside the bot every loop, so no desk/executor signal is needed for exits - the executor stays entry-only.
- Requires a bot restart to load.

**Verify / operate:**
- Restart the bot, open a desk trade, and watch the stop ratchet in the log (`stoploss_last_update`) or on the dashboard.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 112 passed.

**Files:** `user_data\strategies\DeskStrategy.py`, `tests\desk\test_strategy.py`, `CHANGELOG.md`

## 2026-12-19 - Desk fades the technician's setups by default

**Project:** `freqtrade`
**When:** 2026-12-19 13:17 PST
**Summary:** The desk now trades the mirror of the technician's setup (same entry zone, inverted side, mirrored target) because 31 of 31 completed faded backtests were profitable while the originals lost consistently. The committee is told the setup was faded and why, and the executor receives the faded side.

**Details:**
- `desk/orchestrator.py`: after a valid technician setup, `apply_variant(tech, fade=True)` runs before the backtest; the effective side flows through the backtest command, sentiment, committee journal and `execute()`. The committee prompt gets a FADED note with the original side and the reason.
- `desk/config.py`: `fade_setups` (env `DESK_FADE_SETUPS`, default on) - set 0 to trade the technician's direction as-is.
- Rationale: median +0.65%/trade, PF 1.73 on the faded setups across many pairs and both sides; the continuation setups were negative in every measured case.
- Tests: 107 passed (2 new: faded side reaches the backtester prompt and the committee note; disabling keeps the original side).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk review --pair BTC/USDC:USDC --side long` - the backtest command should show the inverted side and the committee a FADED note.
- `$env:DESK_FADE_SETUPS = "0"` disables fading.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 107 passed.

**Files:** `desk\orchestrator.py`, `desk\config.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Fade hypothesis holds: 31 of 31 completed runs profitable

**Project:** `freqtrade`
**When:** 2026-12-19 13:13 PST
**Summary:** Re-ran the fade variant across 40 distinct setups from the 6-day journal. 31 completed (9 hit exchange errors) and every completed run had positive expectancy, with 27 of 31 walk-forward stable - median +0.65% per trade, median PF 1.73. Across many pairs and both directions the technician's continuation setups are consistently anti-predictive.

**Details:**
- Method: each distinct valid technician setup (deduped by pair, zone low, stop) replayed through `python -m desk backtest --setup <file> --fade` with a 2s pause between runs; raw rows kept in `user_data\desk\_fade_batch.jsonl`.
- Results: 31/31 positive expectancy; WF stable 27, mixed 4; MC mostly 0.75-0.99; expectancy range ~+0.11% to +1.45% per trade.
- The 9 failures were exchange rate-limit/HTTP errors, not negative results.
- Caveat: still one overall market window (the ~1 month of archive data), and fade is the mirror of the base setup - but the magnitudes and the walk-forward stability are well beyond a coin flip.

**Verify / operate:**
- `Get-Content user_data\desk\_fade_batch.jsonl | ConvertFrom-Json` - one row per run.
- `.\venv\Scripts\python.exe -m desk backtest --setup user_data\desk\setup.json --fade`

**Files:** `desk\backtest.py`, `desk\__main__.py`, `user_data\desk\_fade_batch.jsonl` (gitignored), `CHANGELOG.md`

## 2026-12-19 - Variant knobs (--fade, --target-r) and the first setup-family experiment

**Project:** `freqtrade`
**When:** 2026-12-19 12:46 PST
**Summary:** Added two experimental backtest knobs and ran 6 real setups through baseline, 2.5R target and fade. Wider targets made expectancy worse everywhere; fading every setup was profitable on all five runs that completed (PF 1.4-2.2, MC 83-99%), so the technician's continuation thesis looks systematically backwards at these zones. One market window only - treated as a hypothesis, not a green light.

**Details:**
- `desk/backtest.py`: `apply_variant(setup, target_r, fade)` - fade flips the side and mirrors the target across the zone mid; target_r replaces the target with mid +/- N x stop x mid. `desk/__main__.py` exposes `--target-r` and `--fade`.
- Results (expectancy per trade): base -0.33% to -0.70%; 2.5R -0.47% to -1.35% (win rate drops to ~16%); fade +0.27% to +0.84% with walk-forward stable on 3 of 5 and Monte Carlo 83-99%.
- Caveats: one market window; fade is nearly the mirror image of the base, so not independent evidence; several runs failed with exchange rate limits after back-to-back backtests.
- Tests: 105 passed (2 new).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk backtest --setup user_data\desk\setup.json --fade`
- `.\venv\Scripts\python.exe -m desk backtest --setup user_data\desk\setup.json --target-r 2.5`

**Files:** `desk\backtest.py`, `desk\__main__.py`, `tests\desk\test_backtest.py`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Committee gets the primary pair's own numbers alongside the basket

**Project:** `freqtrade`
**When:** 2026-12-19 11:31 PST
**Summary:** The committee kept raising "only N of M basket trades were the pair itself" on nearly every manual run. The basket metrics now include the primary pair's own block (trades, win rate, expectancy) and its share of the sample, and the committee prompt explains how to weigh family evidence against pair evidence instead of treating dilution as a standing veto.

**Details:**
- `desk/backtest.py`: `pair_metrics(stats, pair)` pulls the pair's row from `results_per_pair`; `run_backtest` adds `primary` (that block) and `primary_share` (primary trades / total) to the result.
- `.opencode/agents/desk-committee.md`: basket rule - a small primary share is expected, never veto only because of it; weigh `primary` for pair-specific consistency and the pooled numbers for statistical power; call out a strongly negative primary pair against a positive family.
- Why: with 6 pairs the primary often contributes under 15% of the trades, so the critique repeated without changing the decision.
- Tests: 103 passed (1 new).

**Verify / operate:**
- Run `.\venv\Scripts\python.exe -m desk review --pair WLD/USDC:USDC --side long` - the backtest JSON should now show `primary` and `primary_share`.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 103 passed.

**Files:** `desk\backtest.py`, `.opencode\agents\desk-committee.md`, `tests\desk\test_backtest.py`, `CHANGELOG.md`

## 2026-12-19 - Technician and committee on Gemma 4 26B for the big RPD allowance

**Project:** `freqtrade`
**When:** 2026-12-19 11:25 PST
**Summary:** Gemini Flash kept hanging to the 180s attempt timeout under the shared 5 RPM free-tier pool (a finished cycle had 4 technician and 3 committee timeouts), so the two no-tool reasoning agents moved to Gemma 4 26B A4B - the Google model with the 14,400 RPD allowance - which answers in 1.6s. Sentiment and executor stay on Flash-Lite because they need tools (browsing, shell).

**Details:**
- Probes: `google/gemma-4-26b-a4b-it` -> ok in 1.6s; `#thinking` variant -> timeout at 120s, so the plain model is used; `gemma-4-31b-it` timed out earlier.
- `.opencode/agents/desk-technician.md` and `desk-committee.md`: model `google/gemma-4-26b-a4b-it`; rosters put it first with Gemini Flash second.
- Trade-off noted: Gemma 26B is smaller than Gemini Flash, but the committee is a checklist over supplied numbers and the alternative was repeated 180s hangs. Tool-using stages were not moved.
- The preceding cycle (old lineup): 6 reviewed, 0 agreed, 1 real committee verdict (WLD long - 48 basket trades, PF 0.25, MC 0%, vetoed, with the sharp note that only 5 of 48 basket trades were WLD itself).
- `agent-check`: 6 checked, 0 swapped, 0 offline.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - all keep.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `.opencode\agents\desk-technician.md`, `.opencode\agents\desk-committee.md`, `desk\agent_models.json`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-19 - First complete order round trip; stop-tag bug; retry chain reachable

**Project:** `freqtrade`
**When:** 2026-12-19 11:09 PST
**Summary:** The paper bot completed its first full open -> fill -> close round trip (BTC long, 2x, closed by a forced limit exit). Along the way three real bugs surfaced: market entry needs `entry_pricing.price_side = "other"` or the bot refuses to start; `DeskStrategy.custom_stoploss` read `trade.entry_tag`, which does not exist, so the per-trade stop never armed; and with a 3-attempt cap the committee chain never reached the one online model (Grok) when Gemini rate-limited.

**Details:**
- A strategy change needs a bot restart: the running process keeps the old DeskStrategy loaded (a submitted order stayed a limit order until restart).
- `user_data/config.json`: `entry_pricing.price_side` now `"other"` - freqtrade rejects market entry orders with `"same"` ("Market entry orders require entry_pricing.price_side = other").
- `user_data/strategies/DeskStrategy.py`: `custom_stoploss` uses `trade.enter_tag` (the Trade attribute; `entry_tag` raised AttributeError every candle, leaving only the -10% guard stop).
- `desk/config.py`: `agent_max_attempts` default 3 -> 6 so the retry chain can reach its last entry (committee chain has 6 models; Grok is last and was never tried).
- `tests/desk/test_strategy.py`: stub trade uses `enter_tag`.
- Note: Gemini Flash free tier is 5 RPM shared across four Google agents; a 429 makes the provider retry with backoff until the 180s attempt timeout, which is what made the committee stage look stuck for many minutes. The running cycle keeps the old attempt cap until it restarts.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk status` - trade 1 closed, wallet back.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `user_data\config.json`, `user_data\strategies\DeskStrategy.py`, `desk\config.py`, `tests\desk\test_strategy.py`, `CHANGELOG.md`

## 2026-12-19 - Verified RSS source list for sentiment

**Project:** `freqtrade`
**When:** 2026-12-19 10:32 PST
**Summary:** Tested seven candidate RSS feeds with the same webfetch tool the sentiment agent uses. CoinDesk (feedburner), The Block, CryptoSlate, The Defiant and CCN work; the CoinDesk arc feed fails and cryptocurrency.cv is a website, not a feed. The prompt now lists the verified feeds and tells the agent to read titles/dates/sources only and dedupe.

**Details:**
- Working: `https://feeds.feedburner.com/CoinDesk`, `https://www.theblock.co/rss.xml`, `https://cryptoslate.com/feed/`, `https://thedefiant.io/feed/`, `https://www.ccn.com/rss-feeds/crypto/` - plus the existing Google News per coin and CoinTelegraph.
- Not added: `https://www.coindesk.com/arc/outboundfeeds/rss/?outputType=xml` (fetch failed - the feedburner URL covers CoinDesk) and `cryptocurrency.cv` (returns an HTML page; no feed path was given).
- Filtering tip applied: ignore descriptions and media tags, dedupe syndicated stories. The User-Agent/Accept and conditional-GET tips do not apply to this path: the agent's webfetch sets no custom headers and does one-shot fetches rather than polling.
- `.opencode/agents/desk-sentiment.md` updated.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk review --pair ETH/USDC:USDC --side long` - the sentiment session should fetch an RSS feed first.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `.opencode\agents\desk-sentiment.md`, `CHANGELOG.md`

## 2026-12-19 - Sentiment research: RSS-first, browse only for interactive pages

**Project:** `freqtrade`
**When:** 2026-12-19 10:11 PST
**Summary:** The sentiment agent now researches via RSS feeds fetched with webfetch (Google News per coin + CoinTelegraph), reserves browse MCP for pages that need a real browser, and never calls web search. Verified live: an ETH long scored 0.8 in 9s on Flash-Lite with real headlines, where earlier runs returned 0.0 with no data.

**Details:**
- `.opencode/agents/desk-sentiment.md` rewritten around a research order: (1) RSS - `https://news.google.com/rss/search?q=<COIN>+crypto&hl=en-US&gl=US&ceid=US:en` and `https://cointelegraph.com/rss` (both verified to return XML via a plain fetch); (2) project blog/docs or exchange announcement pages when the feed raises a question; (3) browse MCP only for a page that needs JavaScript or login - it drives the operator's browser, which may not be connected in unattended runs, so skip it instead of waiting and close tabs; (4) never web search (no provider configured on this desk).
- Budget stays at 3 fetches total; never retry a dead site; feeds are read for titles/dates/sources only.
- Live smoke: `[desk] sentiment ETH/USDC:USDC long -> desk-sentiment via google/gemini-3.5-flash-lite#high` ok in 9s, score 0.8 with ETH ETF-inflow and S&P DeFi-risk headlines.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk review --pair ETH/USDC:USDC --side long` - the sentiment session should fetch an RSS feed first.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `.opencode\agents\desk-sentiment.md`, `CHANGELOG.md`

## 2026-12-19 - Free-first restored; Grok Build back to final fallback

**Project:** `freqtrade`
**When:** 2026-12-19 09:15 PST
**Summary:** After the qwen removal the committee and executor briefly ran on the Grok Build subscription. The operator wants the experiment as free as possible, so the desk is back on free models: committee on Gemini Flash, executor on Flash-Lite, Gemma 4 26B added to the scout, and Grok Build closes every roster as the final fallback again.

**Details:**
- Probed the suggested free candidates: `glm-5.3-flash` and `step-5-preview` timed out at 120s and again at a 180s retry; `gemma-4-31b-it`, `nemotron-3.5-bolt-e4b` and `kimi-k3.1-pro` timed out at 120s; `gemma-4-26b-a4b-it` answered in 2.8s and `laguna-xs-2.1` in 14.5s.
- `desk/agent_models.json`: committee and executor rosters start with Google and end with `grok-4.7#xhigh` / `#medium`; scout gained `google/gemma-4-26b-a4b-it` (14,400 RPD tier) after Flash-Lite.
- `.opencode/agents/desk-committee.md` -> `google/gemini-3-flash-preview#high`; `desk-executor.md` -> `google/gemini-3.5-flash-lite#high`.
- Caveat: all Google models share one project quota, so technician, committee, sentiment and executor draw from the same RPM/RPD pool; when it runs dry, Grok Build is the backstop.
- `agent-check`: 6 checked, 0 swapped, 0 offline.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - all keep.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_models.json`, `.opencode\agents\desk-committee.md`, `.opencode\agents\desk-executor.md`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-19 - qwen removed: committee/executor on Grok Build, technician/sentiment on Google

**Project:** `freqtrade`
**When:** 2026-12-19 08:39 PST
**Summary:** qwen4-35b-a3b was taking up to 180s per turn on NIM and failed once with a masked error, so it is gone from every roster and agent file. Probe latencies at decision time: Gemini Flash 1.6s, Flash-Lite 1.7s, Grok 4.7 1.7s. The committee and executor now run on the Grok Build subscription, the technician and sentiment on Google's free tier.

**Details:**
- `desk/agent_models.json`: qwen removed everywhere; rosters reordered around the new assignments (scout laguna, backtester inkling, technician Gemini Flash, sentiment Flash-Lite, committee Grok 4.7 #xhigh, executor Grok 4.7 #medium).
- `.opencode/agents/desk-{technician,sentiment,committee,executor}.md`: model lines updated.
- This supersedes the earlier "Grok Build last" rule for the committee and executor: with qwen gone, the subscription models are the reliable workhorse while Google keeps its small shared RPD pool.
- `agent-check` afterwards: 6 checked, 0 swapped, 0 offline.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - all keep.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_models.json`, `.opencode\agents\desk-technician.md`, `.opencode\agents\desk-sentiment.md`, `.opencode\agents\desk-committee.md`, `.opencode\agents\desk-executor.md`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-19 - Rosters ordered by reliability, capped free models last

**Project:** `freqtrade`
**When:** 2026-12-19 08:27 PST
**Summary:** A cycle still hit "Free usage limit reached" on muse and subq even after the health check had swapped the current models: the swap changes the current model only, and the retry chain still walked into the capped OpenCode free pool. Every roster is now ordered nvidia -> Google (Flash-Lite before Flash) -> OpenCode free pool -> Cloudflare -> Grok Build, so retries land on working models first.

**Details:**
- Evidence from the journal: muse served 97 calls today before its cap (it was the current model on technician/sentiment/committee until 06:02 PST), the sentiment stage failed on the cap at 05:49 PST, and the technician at 08:22 PST failed over qwen -> muse (capped) -> subq (capped), reporting the free-limit error as its final message.
- `desk/agent_models.json`: reordered all six rosters. Flash-Lite moved ahead of the free pool; the committee and technician keep Flash as a late fallback; the executor starts with qwen, then minimax, laguna, Flash-Lite, the free pool and Grok.
- Note: the daily free messages are per model across the account, so the desktop chat (subq-savant) and the desk share subq's allowance.
- `agent-check` afterwards: 6 checked, 0 swapped, 0 offline.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - all keep.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_models.json`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Google free-tier limits mapped onto the rosters

**Project:** `freqtrade`
**When:** 2026-12-19 07:59 PST
**Summary:** The operator shared Google's free-tier limits (Flash ~5 RPM and 20-500 RPD shared per project, Flash-Lite ~15 RPM / ~500 RPD, RPD resets at midnight Pacific, free-tier prompts used for training). Flash-Lite was verified online and added to the light, volume-heavy rosters ahead of the Grok fallback, and the committee moved off Gemini Flash onto Qwen, leaving Flash only as a late fallback.

**Details:**
- `desk/agent_models.json`: `google/gemini-3.5-flash-lite#high` added before the Grok fallback on scout, backtester and sentiment. Gemini Flash remains only as a late fallback on technician and committee.
- `.opencode/agents/desk-committee.md`: model `google/gemini-3-flash-preview#high` -> `nvidia/qwen/qwen4-35b-a3b`. The committee runs most often and sees account state, so it should not burn a small shared RPD pool or send trading data to free-tier training.
- Probe: `google/gemini-3.5-flash-lite#high` -> ok.
- Not added: Gemma 4 (14,400 RPD is attractive, but its tool-calling is unverified).
- Pacing: no throttle needed - the desk is sequential and peaked at 5 calls in any 60s window over 5 days, far under every RPM cap (NVIDIA account 40 RPM, Google Flash 5 RPM).

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` -> 6 checked, 0 swapped, 0 offline.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_models.json`, `.opencode\agents\desk-committee.md`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-19 - Grok Build final fallbacks and a mid-tier NVIDIA committee fallback

**Project:** `freqtrade`
**When:** 2026-12-19 06:27 PST
**Summary:** Every desk agent's roster now ends with a Grok Build model as the last-resort fallback, chosen for the stage's needs, and the committee gained qwen4-35b-a3b ahead of Gemini. Both Grok models were probed successfully from the desk.

**Details:**
- `desk/agent_models.json`: scout and backtester end with `grok-build/grok-4.3#low` (light annotation and command relay); sentiment and executor with `grok-build/grok-4.7#medium` (browsing judgment, strict JSON reliability); technician with `grok-build/grok-4.7#high` (setup design); committee with `grok-build/grok-4.7#xhigh` (the final risk decision).
- Committee mid-tier: `nvidia/qwen/qwen4-35b-a3b` inserted after the OpenCode free models and before `google/gemini-3-flash-preview#high`, whose free tier is about 20 requests/day.
- Probes: `grok-build/grok-4.3#low` -> ok and `grok-build/grok-4.7#xhigh` -> ok.
- `agent-check`: 6 checked, 0 swapped, 0 offline.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk agent-check` - all agents keep.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_models.json`, `FT-OPERATIONS.md`, `CHANGELOG.md`

## 2026-12-19 - Agent health visible: probe reasons, dashboard Agents tab, executor fallback

**Project:** `freqtrade`
**When:** 2026-12-19 06:19 PST
**Summary:** The OpenCode free pool hit its daily cap and the desk-executor had no usable model left in its chain, with no way to see why from the plain output. `agent-check` now prints the probe reason for swapped or offline agents, the dashboard has an Agents tab (latest health run, per-model probes, recent agent errors) fed from the journal, and the executor roster gained fallbacks so it can swap instead of going dark.

**Details:**
- `desk/agent_health.py`: a swap reason now keeps the failure detail, e.g. "nemotron-3.5-lightning-free offline: Free usage limit reached -> qwen4-35b-a3b online", instead of just "first online preference".
- `desk/__main__.py`: `agent-check` plain output appends the reason when the action is swap or offline.
- `dashboard.py`: new Agents tab - latest `agent_health` journal entry as a table (agent, action, current, target, reason), the model probe results, and the last 10 stage errors from the journal.
- `desk/agent_models.json`: executor roster is now minimax-m3.1-flash -> qwen4-35b-a3b -> laguna-xs-2.1 -> the OpenCode free models. Applied `agent-check --apply`: executor swapped nemotron -> qwen (0 offline). The committee sits on Gemini 3 Flash (last resort, ~20 requests/day) because the free pool is capped - expect it to fall back again after heavy use.
- Observation: the free limits appeared to reset around 00:00 UTC, so the capped models come back on their own.

**Verify / operate:**
- Dashboard on 8510 -> Agents tab shows the last check, probes and recent errors.
- `.\venv\Scripts\python.exe -m desk agent-check` - reasons now print next to swaps/offline.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed.

**Files:** `desk\agent_health.py`, `desk\__main__.py`, `desk\agent_models.json`, `dashboard.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

## 2026-12-18 - Scout annotates only the capped shortlist and stops probing

**Project:** `freqtrade`
**When:** 2026-12-18 20:08 PST
**Summary:** The scout was asked to annotate every screened pair (38-39 today) while the cycle kept only 6, so its JSON ran to thousands of characters and got truncated - the source of the recurring malformed-JSON scan errors. It also wasted turns exploring the repository and feeding JSON to the `execute` tool as JavaScript. The cap now applies before the prompt, and the scout is told to answer immediately with the contract.

**Details:**
- `desk/orchestrator.py`: `scan()` slices the screened candidates to `limit` BEFORE building the snapshot context and scout prompt (the return value uses the same list). Previously the full 38-pair list went into the prompt and only the final result was capped.
- `.opencode/agents/desk-scout.md`: new rule - never use glob, grep, read, shell or execute; the snapshot and contract are all the input it needs.
- Evidence from the scout session on 2026-12-18: `execute` called with JSON lines (SyntaxError "Code must be plain JavaScript"), globs for `**/desk/scouts/**/*.json` and `**/desk/**/*.py`, a grep for thesis|invalidation|scout, a mistyped path (`d desk\screen.py`), and a plan to write theses "for each of the 39 pairs".

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 102 passed (new test asserts the scout prompt lists 6 of 8 screened pairs).

**Files:** `desk\orchestrator.py`, `.opencode\agents\desk-scout.md`, `tests\desk\test_orchestrator.py`, `CHANGELOG.md`

## 2026-12-18 - Agent prompt tuning from a journal review

**Project:** `freqtrade`
**When:** 2026-12-18 19:31 PST
**Summary:** Reviewed five days of agent turns. The technician contract is clean (120 outputs, every field present, drops are genuine market rejections). The scout sometimes wraps its JSON in tool-call tags or fences; the sentiment agent wasted ~40% of runs on the unavailable web search and twice hung for 600s; the committee three times claimed its inputs were missing when they were present. Prompt rules and a required-key parser guard address each.

**Details:**
- `desk/orchestrator.py`: `parse_json(text, required=...)` keeps scanning until an object carries the key; `_json_agent` forwards it and `scan()` requires `"candidates"` - a preamble fragment can no longer silently produce an empty scan. Replaying the stored scout outputs: 10 of 12 past failures now parse; the other 2 are genuinely malformed (truncated) JSON.
- `.opencode/agents/desk-scout.md`: emit the JSON once as plain text - no fences, no `<tool_call>`/`<arg_value>` tags, no commentary; short sentences to avoid truncation.
- `.opencode/agents/desk-sentiment.md`: at most 3 pages or one failed attempt, then return; never retry a dead site; 0.0 with empty headlines when nothing is reachable (the browsing cap targets the 600s hangs).
- `.opencode/agents/desk-committee.md`: every input section is always in the prompt; never claim one is missing - name the empty field instead.
- `desk-executor` had a single turn ever, so nothing to tune there.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 101 passed.
- Watch a cycle: `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh`.

**Files:** `desk\orchestrator.py`, `.opencode\agents\desk-scout.md`, `.opencode\agents\desk-sentiment.md`, `.opencode\agents\desk-committee.md`, `tests\desk\test_orchestrator.py`, `CHANGELOG.md`

## 2026-12-18 - Backtester gets the exact command, stops probing the CLI

**Project:** `freqtrade`
**When:** 2026-12-18 19:15 PST
**Summary:** The desk-backtester often burned attempts running `--help`, grep and sed to discover the backtest CLI - and since its shell permission only allows `*desk backtest*`, every probe except `--help` was rejected with "Permission denied: shell". The orchestrator now sends the fully built command (setup values filled in) and the agent is told never to probe.

**Details:**
- `desk/orchestrator.py`: the backtest prompt includes the literal `python -m desk backtest --pair ... --side ... --stop ... --entry-low ... --entry-high ... --target ...` command built from the technician setup (missing zone/targets fall back to 0.0), plus an explicit "nothing else" rule. The archive-path line was dropped: the agent cannot inspect files anyway.
- `.opencode/agents/desk-backtester.md`: rule added - run only the given command; `--help`, grep, sed and other probes are rejected by the shell permission and waste an attempt.
- Root cause of the confusing errors: the agent's permissions are `shell * deny` plus `shell *desk backtest* allow`, so probes partially succeed (`--help`) and mostly fail, which invites more probing.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk review --pair APT/USDC:USDC --side long` - the backtester session should run one command and return the JSON.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 100 passed.

**Files:** `desk\orchestrator.py`, `.opencode\agents\desk-backtester.md`, `CHANGELOG.md`

## 2026-12-18 - Wider candidate cap (6) and a per-side correlation cap

**Project:** `freqtrade`
**When:** 2026-12-18 18:33 PST
**Summary:** The desk reviewed only 3 candidates per cycle while 4 position slots were open and 38 of 42 pairs passed the screen, and the risk guard had no rule against stacking the same direction - on a trending day every candidate is the same side (all 38 were long), so four filled slots could be one correlated ~10% bet. Cycles now review up to 6 candidates, stop early once the position cap is reached, and the risk guard allows at most 2 open positions per side.

**Details:**
- `desk/__main__.py`: `cycle --max-candidates` default 3 -> 6.
- `desk/orchestrator.py`: `scan(..., limit=6)` no longer hard-caps the shortlist at 3; `cycle()` passes the limit, and breaks out of the review loop (journal `cycle/skipped` "position cap reached") when open positions >= `max_positions`.
- `desk/risk.py`: `OrderPlan` carries `open_long`/`open_short`; `RiskEnvelope.max_positions_per_side = 2`; `evaluate()` rejects a third same-side position with "<side> position cap reached (n/2)". Total cap, margin and per-trade risk checks are unchanged.
- `desk/orchestrator.py`: `account_trades()` and `side_counts()` feed the plan and the committee prompt (`open_positions=N (long=X, short=Y)`), so the committee can weigh correlated exposure with real numbers.
- Rationale: with more candidates the chance of correlated stacking grows, so the widening and the cap ship together.

**Verify / operate:**
- `.\venv\Scripts\python.exe -m desk cycle --watchlist --refresh` - up to 6 candidates reviewed, stops at the 4-position cap.
- `.\venv\Scripts\python.exe -m pytest tests\desk -q` -> 100 passed.

**Files:** `desk\risk.py`, `desk\orchestrator.py`, `desk\__main__.py`, `tests\desk\test_risk.py`, `tests\desk\test_orchestrator.py`, `FT-OPERATIONS.md`, `STARTUP.md`, `CHANGELOG.md`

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
