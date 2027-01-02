---
title: >-
  Desk fix 2026-12-23: BE lock slippage cushion, Trail armed label, DYM #47
  threshold check
tags:
  - freqtrade
  - desk
  - be-lock
  - slippage
  - stop-loss
  - dashboard
  - trailing-stop
  - fix
lifecycle: permanent
createdAt: '2026-12-24T02:30:51.345Z'
updatedAt: '2027-01-02T17:46:18.630Z'
role: reference
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: dashboard-open-trades-trail-armed-and-fee-be-lock-read-store-87a0ebd1
    type: related-to
  - id: trade-review-2026-12-23-pst-wld-short-16-0-577r-trail-armed--8cfcb209
    type: related-to
  - id: desk-fixes-2026-12-27-backtest-guardrail-funding-pagination--13c6d541
    type: related-to
  - id: trade-review-2026-12-29-hype-long-60-0-1666-usdc-be-lock-sto-3b519896
    type: related-to
  - id: desk-fix-2026-12-29-be-lock-slippage-cushion-widened-to-0-15-85c0a275
    type: related-to
  - id: trade-review-2027-01-02-09-45-pst-xrp-long-87-1-01-usdc-trai-373068f0
    type: related-to
memoryVersion: 1
---
# Desk fix 2026-12-23 - BE lock slippage cushion and Trail armed label correction

## Context

Follow-up to the XPL #17 review (trade-review-2026-12-24-xpl-short-17-0-05r-on-fee-be-lock-tr-b2404469). XPL short #17 closed -0.050R because the 0.5R BE lock was set at exact round-trip fee parity with zero slippage cushion; a normal 0.038% stop-market overshoot turned a small positive into a negative. Freqtrade also labels any custom stop change as trailing_stop_loss / is_stop_loss_trailing=1, even when only a be_lock event was stored.

## Decisions

- Chose a flat 0.05% slippage cushion (`be_slippage_buffer = 0.0005`) over ATR-adaptive pacing for now. Observed overshoots did not track ATR well: TRUMP #5 had ATR 0.110% with 0.154% overshoot; XPL #17 had ATR 0.284% with 0.038% overshoot. Flat is simple and covers normal stop-market fills; revisit ATR-adaptive only if 10-20 BE-lock fills show volatility scaling. No fixed buffer can cover gap fills (e.g. PUMP #15 1.04% initial-stop gap).
- Kept the buffer capped inside the 0.5R excursion (`max_lock = max(0, 0.5 * stop - 1e-5)`) so a very tight stop cannot invert at arming and trigger immediately.
- Dashboard `Trail armed` must use only a stored `trail` event from stop_events.jsonl, never freqtrade's is_stop_loss_trailing flag.

## Implemented

- `user_data/strategies/DeskStrategy.py`: added `be_slippage_buffer = 0.0005` and `be_lock_price()`; 0.5R lock is now entry *(1 +/- (round_trip_fee + buffer)) = entry +/- 0.14% on normal stops. XPL #17 stop moves 0.02496351 -> 0.02495102; with the observed 0.038% overshoot net would be about +0.17 USDC (+0.018R) instead of -0.4565 USDC (-0.050R). DeskStrategy.py is gitignored under user_data/*; the live BOT-HOUSE edit is local, synced in the handoff zip.
- `desk/dashboard_view.py` (new): extracted pure dashboard framing helpers; `Trail armed` now uses stored trail event only; closed trades with trailing_stop_loss and only a stored be_lock show `BE lock (trailing_stop_loss)`.
- `dashboard.py`: imports helpers from desk/dashboard_view.py.
- Tests: `tests/desk/test_strategy.py` updated for buffered BE lock plus short-side, tight-stop cap and XPL slippage regression; `tests/desk/test_dashboard_view.py` added for stored-trail-only arm and BE-lock closed label.
- Docs: CHANGELOG.md, STARTUP.md, FT-OPERATIONS.md updated.
- Verification: `python -m pytest tests/desk -q` -> 183 passed; py_compile passed; Streamlit AppTest rendered dashboard with no exception.
- Committed and pushed to origin/develop as `d072bc7ee` (also pushed pending memory commits 443430f36 and db525bf17). Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip` with the changed docs/code/tests and DeskStrategy.py.

## DYM short #47 BE-lock check (2026-12-27, report only)

Follow-up to trade 47 in the overnight 45-49 review. DYM short #47 closed net -0.2253 after a BE lock whose 0.05% cushion was smaller than one tick. Operator left `be_slippage_buffer` unchanged at 0.0005.

- Entry 0.00857 short, amount 86,685.1, funding fee -0.4238955 (short paid negative funding), round-trip fees 0.6682121, gross +0.8669, net -0.2253.
- Break-even net exit price 0.0085574026. Current buffer 0.0005 gives raw lock 0.008558, which short-side price rounding stores as 0.00855 (tick 0.00001); actual exit fill was 0.00856 (one tick over) -> net -0.2253.
- With zero fill overshoot the stored 0.00855 stop already nets +0.6420. With the observed one-tick overshoot, buffer must be > 0.0014337223 (round 0.001434, e.g. 0.0015) so stored stop becomes 0.00854 and exit 0.00855 -> net +0.6420.
- Raw no-tick threshold is buffer < 0.0005699409 (about 0.00057). Buffers between about 0.00057 and 0.001434 still round to the same stored 0.00855 stop, so a computed ~0.00080 threshold alone is not enough. No strategy change applied.

## Pending operator action

- Bot PID 23540 on BOT-HOUSE (and dashboard PID 27540 on :8510) were left running on old in-memory code. Restart the desk bot when ready and refresh the dashboard. Open trade #16 WLD is already trail-locked at 0.25692, so the new BE buffer will not move its stop.
- On the next normal be_lock event, expect stop at entry +/- 0.0014 for stops with enough 0.5R room.
