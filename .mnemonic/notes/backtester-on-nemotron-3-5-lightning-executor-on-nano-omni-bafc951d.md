---
title: 'Backtester on Nemotron 3.5 Lightning, executor on Nano Omni'
tags:
  - freqtrade
  - desk
  - models
  - nvidia
lifecycle: permanent
createdAt: '2026-12-24T18:56:23.435Z'
updatedAt: '2026-12-24T19:10:29.954Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-agent-model-roster-rules-limits-providers-and-model-typ-123fa397
    type: related-to
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: scout-scan-must-pass-laguna-or-opencode-uses-the-kimi-defaul-08139cb7
    type: related-to
memoryVersion: 1
---
Inkling-2-mini was timing out on the desk backtester and executor and falling over to google/gemini-3.5-flash-lite#high. A pong probe is not enough. On 2026-12-24 the same SOL short command the backtester runs was used as the test: python -m desk backtest --pair SOL/USDC:USDC --side short --stop 0.0084 --entry-low 61.3 --entry-high 61.5 --target 60.57. The direct run returned 124 trades, profit factor 1.425, expectancy 0.002376, Sharpe 6.90.

nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning returned those exact figures in 70s. nvidia/nvidia/nemotron-3.5-lightning-30b-a3b matched them in 111s. nvidia/minimaxai/minimax-m3.1-flash and nvidia/thinkingmachines/inkling-2-small were still running at the 150s cutoff. The desk attempt limit is 360s.

The operator chose Lightning for the backtester and Nano Omni for the executor. Live files .opencode/agents/desk-backtester.md and desk-executor.md, PROFILES["nvidia"] in desk/agent_health.py, and the first slot of each list in desk/agent_models.json now point there. Gemini Flash-Lite stays the next fallback. Inkling-2-mini is no longer the first backtester preference. The next cycle picks this up without a bot restart. The handoff zip desk-handoff-2026-12-13.zip was rebuilt with these files.
