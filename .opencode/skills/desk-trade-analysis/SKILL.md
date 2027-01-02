---
description: Review closed desk trades - report only, never change knobs
---

# Desk trade analysis

Report-only review of closed trades for the AI perps desk (Freqtrade dry run).
Read, score, list anomalies, recommend. Never edit config, strategy, journal or
state, never restart the bot, never write a changelog entry - only a separate
operator request authorizes a change.

## Sources, in priority order

1. `tradesv3.dryrun.sqlite` (repo root): `trades` (one row per round trip) and
   `orders` (one row per fill).
2. `user_data/desk/journal.jsonl` plus `user_data/desk/archive/journal_*.jsonl`.
   The active file is the recent tail; older complete Pacific days and older
   rules versions live in the sibling `archive/` directory
   (`journal_NNNN_vX_YYYYMMDD-YYYYMMDD.jsonl`). Read both for any trade whose
   cycle may have rotated. `python -m desk journal --include-archive` prints
   the combined history; `journal check --include-archive` validates it.
   A row with no `rules_version` is rules v1. v2 is the 2026-12-23 18:58:57
   PST BE-lock restart; v3 is the 2026-12-25 fade skip + full-candle signal
   flip delay + exchange leverage cap; v4 is the 2026-12-27 backtest
   PF/Sharpe + Monte Carlo/walk-forward gate + paginated funding history +
   deterministic scout JSON repair; v5 is the 2026-12-27 review-time
   deterministic entry guard (fresh 1m snapshot or `stale_snapshot` skip,
   valid `entry_zone`, mark within/near the zone or `mark_outside_entry_zone`
   skip, market context in the committee prompt and `trade_context`); v6 is
   the 2026-12-28 pre-execute entry guard (the same freshness, zone-drift and
   first-target-R checks rerun immediately before `forceenter`; a block is
   `risk/blocked` with `guard_status`, `check: before_execute` and live
   market fields, and `trade_context` records the live pre-execute mark);
   v7 is the 2026-12-29 BE-lock slippage cushion widened from 0.05% to 0.15%
   (the 0.5R lock is `entry * (1 +/- (0.09% fee + 0.15% cushion))`; Epoch 001
   v7 started 2026-12-29 with the count reset after this knob change); v8 is
   the 2026-12-30 funding-aware BE lock (SUPER #65 follow-up: accrued funding
   cost per unit is added to the 0.5R lock distance, rebates ignored; the lock
   tightens on each update as funding builds and is capped at 0.5R past entry;
   every stop_events row records `funding_fees`; Epoch 001 v8 started
   2026-12-30 with the count reset after this stop-logic change); v9 is the
   2026-12-30 freshness guard fix (UNI #68 follow-up: `archive_age_min` is
   measured from the last closed 1m bar (`open_time + 1m`),
   `DESK_MAX_SNAPSHOT_AGE_MIN` default lowered from 10 to 2 minutes so stale
   snapshots trigger one per-coin refresh before technician/execute and are
   rejected if still stale, and `trade_context` records the fill `open_rate`
   next to the live pre-execute `mark`; Epoch 001 v9 started 2026-12-30 with
   the count reset after this guard change); v10 is the 2027-01-01
   technician/backtester contract fix (technician prompt requires `targets[0]`
   >= 1R from the entry-zone midpoint and forbids repo/code tools; backtester
   replies must carry the full 25-key output shape with matching pair/side or
   fail closed as a `backtest` stage `error` with a `backtester`-stage veto;
   Epoch 001 v10 started 2027-01-01 with the count reset after this validation
   change).
   Fields:
   `cycle/start` (knobs in force), `scan`, `technician`, `fade/applied`,
   `skipped` (guard reason: `stale_snapshot`, `entry_zone_invalid`,
   `mark_outside_entry_zone`, `side_slots_full`, `stop_too_tight`, ...),
   `backtest`, `sentiment`, `committee` (decision + account snapshot +
   market), `risk` (sizing plus `blocked` cooldown, already-open or
   pre-execute guard rows with `guard_status`), `execute` (fill result beside
   the live pre-execute `market`), `trade_context`
   (per-trade decision snapshot, including the live pre-execute `mark`,
   `archive_age_min`, `entry_zone`, `zone_drift` on v6+; on v9+ also the fill
   `open_rate` beside the live mark; older rows carry the
   review snapshot), `close` (exit reason, profit, funding), `agent_health`.
   Split the scorecard at a rules-version change the same way you split an
   epoch.
3. `user_data/desk/stop_events.jsonl`: the stop-management path per trade
   (event type, peak/MAE in R, ATR, previous vs new stop).
4. `user_data/desk/desk_state.json`: daily loss lock and day baseline.
5. `user_data/data/archive/hyperliquid/1m/{COIN}.parquet` only for forward
   paths and counterfactuals; `user_data/data/hyperliquid/futures/` for
   funding-rate history. `desk archive-watch` refreshes that coin shortly
   after a desk trade's close minute ends, and again 30 minutes later. A
   review before the second refresh will not have the forward bars yet; say
   so. A missing tail the next refresh can still fill is not a permanent gap.
   The archive drops the forming minute, so the last stored bar is the last
   closed minute.

Stored readings beat reconstruction. If the journal or DB stores a value the
engine used, read it - never recompute it from candles. A missing key stays
missing; do not backfill it or call it a bug.

## Unit and window

- One round trip = one `trades.id`. Never mix individual `orders` rows into
  the same PnL total; report a scale-out fill beside its remainder.
- State the window (UTC; convert to Pacific only for display), the desk mode
  (dry run), and the source hierarchy you used.
- Join the trade to its decision: `trades.enter_tag` is
  `desk:<cycle_id>:sl=<distance>:fd=<0|1>`; use `<cycle_id>` for journal
  stages. `fd=1` means the fade flipped the setup (faded side traded),
  `fd=0` the technician's own side. Trades opened before 2026-12-19 have no
  `fd` segment - treat that as unknown, not as `0`, and split the scorecard
  by fade state when the window mixes them.
- 1R = `open_rate * sl` from the tag (the tag is authoritative - the DB
  `initial_stop_loss` may be the leverage-scaled guard, not the desk stop).
- MFE/MAE: for a long, `max_rate` is MFE and `min_rate` MAE; for a short,
  reversed. Convert to R with 1R above.

## Scorecard per window

Count, net PnL, win rate, profit factor, gross, fees, funding paid, average R,
long vs short split, and an exit-reason table (`stop_loss`, `exit_signal`,
`desk_tp_7R`, `desk_stale`, `desk_max_hold`, `desk_signal_flip`,
`desk_ltf_reversion`, `desk_max_loss`, `force_exit`) with count, net, peak R and
hold time. Split the window at every strategy/config change (epoch record) -
do not mix eras. The active card is `user_data/desk/epochs/epoch-001.md`;
superseded cards are under `user_data/desk/epochs/archive/`.

## Questions per trade

- What did the desk know at entry? Read `trade_context`: technician side and
  fade flag, mark, snapshot age, entry zone and zone drift (v5+; v9+ also
  fill `open_rate` beside the live mark), backtest
  trades/expectancy/PF/WF/MC, sentiment score, committee confidence and
  reasons, risk margin and risk amount.
- Did the executed trade match the plan? Side, stop distance, leverage,
  margin vs the risk decision, and fill versus the planned entry zone (a
  pre-v5 fill far outside the zone or taken from a stale archive snapshot is
  the KAITO #50 pattern; v5 drops those before entry; v6 rechecks freshness,
  zone drift and first-target R immediately before `forceenter`; v9 measures
  snapshot age from the last closed bar, lowers the default limit from 10 to
  2 minutes with a per-coin refresh before technician/execute, and records
  the fill `open_rate` next to the live mark, so a post-v9
  fill far from the zone points to slippage, not an aged review snapshot).
- Which exit fired, and were its preconditions met? BE lock only after peak
  >= 0.5R (the lock is `entry * (1 +/- (0.09% fee + cushion))` plus accrued
  funding cost per unit on v8+: `-funding_fees / amount` when funding is a
  cost, tightening as funding builds and capped at 0.5R past entry; 0.15%
  cushion on v7+, 0.05% on v2-v6); every stop_events row records
  `funding_fees`; trail only
  after peak >= 0.7R and never looser
  than the prior stop; TP only at R >= 7.0; stale only >= 90 min with peak < 0.25R;
  max-hold only >= 48h with peak < 0.5R; scale-out only at R >= 1.0, once;
  signal flip only on a completed post-entry 5m candle and never for a faded
  `fd=1` trade.
- Does `stop_events.jsonl` agree with the exit reason and price?
- Counterfactual: reprice the stored peak R at other trail/lock settings;
  from a stale/flip exit, check the 1m archive for what price did next inside
  a stated horizon, and report missing bars.

## Red flags

- BE/trail exit not at the price the rule implies, or a stop that LOOSENED.
- BE lock exit net negative after fees and accrued funding on v8+ (pre-v8
  funding-blind locks are the SUPER #65 pattern: lock armed at 0.5R but
  hourly funding cost ate the cushion).
- Stale snapshot beyond `DESK_MAX_SNAPSHOT_AGE_MIN` or a fill `open_rate` far
  from the live `mark` / entry zone on v9+ (UNI #68 pattern: an aged 4.90
  snapshot was used by technician/committee/guard while the fill was 4.9497).
- Scale-out more than once, or the post-scale stop below breakeven.
- TP exit while the trail was tighter; hard-stop fill on the tick a stop
  ratcheted.
- Stale under 90 min or with peak >= 0.25; max-hold under 48h or peak >= 0.5.
- Committee agreed outside the envelope (leverage > 5, margin > 10% equity,
  > 4 positions, > 2 per side), plan leverage above the pair's exchange
  maximum (e.g. SUPER 3x), or executed side != faded side.
- Funding or fees missing from the trade row; execute rows without a matching
  DB trade (join by tag, not the payload trade_id).
- Do NOT flag: a loss that followed the knobs; a stop hit that the mark
  actually traded; a small primary share in a basket backtest.

## Output

Window and sources, headline metrics, exit-reason table, per-trade detail for
the anomalies only, counterfactual section with horizon and missing data, then
the anomaly pass: name the trade id, say whether it looks like a logic bug or a
strategy that lost money while following its knobs, and recommend - do not
apply. Then the epoch record (window, count, PF, win rate, decision). With
fewer than ~30 closed trades everything is descriptive only.

Always end the response with a final `Recommendation:` summary line, even when
nothing needs to change - for example
`Recommendation: no change after Trade #83 analysis`. It comes after the epoch
record, states whether any knob, config, strategy or process change is
recommended, and never applies a change.

After every analysis, remember it: store the report's durable content with the
memory MCP (`remember`, project scope, `cwd` = the desk repo, tags such as
`freqtrade`, `desk`, `trade-review`) so later sessions can recall it. That
memory write is the only write this skill performs - it never authorizes a
change to config, strategy, journal or state.
