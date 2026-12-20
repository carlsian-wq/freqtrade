---
description: Review closed desk trades - report only, never change knobs
---

Load the `desk-trade-analysis` skill (`.opencode/skills/desk-trade-analysis/SKILL.md`) and follow it for the AI perps desk (Freqtrade dry run).

Operator arguments (may be empty - window, pair, side, or since-stamp):

$ARGUMENTS

Report only. Do not edit config, strategy, journal or state, do not restart the bot, and do not write a changelog entry - only a separate operator request authorizes a change.
