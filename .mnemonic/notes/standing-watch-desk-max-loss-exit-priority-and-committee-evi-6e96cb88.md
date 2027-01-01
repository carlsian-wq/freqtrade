---
title: >-
  Standing watch: desk_max_loss exit priority and committee evidence errors
  (2026-12-31)
tags:
  - freqtrade
  - desk
  - standing-watch
  - desk-max-loss
  - committee
  - sentiment
  - walk-forward
lifecycle: permanent
createdAt: '2026-12-31T17:44:00.010Z'
updatedAt: '2027-01-01T19:32:27.482Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466
    type: related-to
  - id: trade-review-2026-12-30-zec-short-67-29-23-usdc-desk-max-los-5f92b025
    type: related-to
  - id: standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7
    type: related-to
  - id: trades-80-81-pump-short-review-trailing-stop-loss-stop-loss--337e4f0e
    type: related-to
  - id: trade-82-near-short-review-trailing-stop-loss-11-33-usdc-v9--a92f33d6
    type: related-to
  - id: trade-83-pump-short-review-be-lock-1-82-usdc-v9-n-10-2027-01-f295d502
    type: related-to
memoryVersion: 1
---
# Standing watch: desk_max_loss exit priority and committee evidence errors

**Operator instruction (2026-12-31):** Keep these two findings from Trade #79 on standing watch in case they become a bigger problem in future trades. **Report-only** - no config, strategy, journal, code, or bot change is authorized. Review these items at each future closed desk trade and summarize frequency; recommend escalation only if the pattern grows or affects execution/sizing.

## Watch 1 - desk_max_loss preempts stop_loss and mislabels stop-through exits

**What happened:**

- **#79 ZEC short (2026-12-31, v9):** initial stop 1023.7392 was crossed; `DeskStrategy.custom_exit` returned `desk_max_loss` at 1026.7 (~-1.244R); requested 1026.7, market-filled 1028.4; net -1.4596R. The stop-loss condition was true on the same tick, but Freqtrade `should_exit` appends custom_exit before stoploss and `freqtradebot._check_and_execute_exit` executes the first flagged exit, so the exit was logged as `desk_max_loss` and masked `stop_loss`.
- **Earlier same pattern - #67 ZEC short (2026-12-30, v7):** stop 977.698832 traded through, exit labelled `desk_max_loss` at requested 985.0 / fill 986.58, net -1.351R.
- Slippage beyond 1R is a separate execution issue (price moving through stop between polls plus market fill); the exit-priority issue is the mislabel/preemption itself.

**What to track each review:**

- For every `desk_max_loss` exit: nominal stop from `stop_events.jsonl`, whether the stop was crossed before detection, whether the stop-loss condition was also flagged, requested vs fill price, overshoot vs nominal stop in % / USDC / R, and exit label.
- Frequency and trend across recent stop-like exits; note repeat clustering, worsening overshoot, or `desk_max_loss` becoming the normal stop path instead of a rare backstop.
- Flag separately when slippage materially exceeds 1R and when a stop-through exit is mislabeled.

**Recommendation on file (not applied):** give STOP_LOSS/TRAILING priority over `custom_exit`, or skip `desk_max_loss` when the stop is already flagged; evaluate exchange-side stops or tighter stop monitoring if stop slippage beyond 1R recurs.

**Baseline:** #67 and #79 both show the `desk_max_loss` stop-through label/preemption pattern.

## Watch 2 - committee evidence errors (sentiment sign, walk-forward wording, size_hint)

**What happened - #79:**

- **Sentiment sign inversion:** sentiment score **-0.6** is side-relative and argues against the short; the sentiment summary explicitly said ZEC was bullish and the score undermined the short thesis. Committee reasons called -0.6 "bearish, aligned with the short." The committee veto list includes "sentiment is strongly against the side."
- **Walk-forward wording upgrade:** backtest verdict was **mixed**; committee said "walk-forward mixed, not fragile," while the committee doc says mixed is never "not fragile" and verdicts must not be upgraded. The same "mixed (not fragile)" wording appeared in committee reasons for #75 and #76 as well.
- **`size_hint` arithmetic inconsistent:** committee claimed ~20.5 ZEC / ~$20.7k notional at 3x gives ~$6.9k margin (6.9% of equity) while citing 2.5% equity ($248) risk on a 1.2% stop. Risk guard ignored `size_hint` and approved 248.01 margin / 8.93 risk amount. No sizing or execution impact.

**What to track each review:**

- For committee agree/veto rows: check sentiment score sign relative to the traded side, exact walk-forward verdict wording against the backtest, MC/WF numbers against stored backtest output, and `size_hint` arithmetic against the risk guard's approved margin/risk.
- Count occurrences by error type and note whether an error coincides with an executed trade, affects a veto gate, or repeats across agent/model runs.
- Keep report-only; flag if any error materially influences entry selection, sizing, or veto decisions.

**Baseline:** sentiment sign error first observed on #79; walk-forward wording recurrence on #75, #76, #79; size_hint inconsistency observed on #79. No sizing impact observed so far because the risk guard sized independently.

## Sources and links

- Trigger review: trade #79 ZEC short note `trade-79-zec-short-review-desk-max-loss-1-4596r-2026-12-31-f7415466`.
- Related earlier watch: `standing-watch-stop-market-fill-overshoot-on-desk-exits-tigh-09b658a7`.
- Related review: `trade-review-2026-12-30-zec-short-67-29-23-usdc-desk-max-los-5f92b025`.
- Reference docs: `freqtrade/strategy/interface.py` (`should_exit` ordering), `freqtrade/freqtradebot.py` (`_check_and_execute_exit`), `DeskStrategy.py` (`custom_exit`, `max_loss_r=1.2`), `.opencode/agents/desk-committee.md`, `.opencode/agents/desk-sentiment.md`.
