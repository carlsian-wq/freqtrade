---
title: 'Desk agent model roster rules: limits, providers and model types'
tags:
  - freqtrade
  - desk-agents
  - models
  - rate-limits
  - roster
lifecycle: permanent
createdAt: '2026-12-19T16:07:54.420Z'
updatedAt: '2027-01-01T23:48:42.449Z'
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
  - id: desk-session-2026-12-20-nvidia-profile-measured-model-speeds-c7814de6
    type: related-to
  - id: backtester-on-nemotron-3-5-lightning-executor-on-nano-omni-bafc951d
    type: related-to
  - id: scout-scan-must-pass-laguna-or-opencode-uses-the-kimi-defaul-08139cb7
    type: related-to
  - id: desk-agent-model-requests-per-minute-during-one-desk-cycle-m-6252aad9
    type: related-to
  - id: desk-agent-check-google-profile-assignments-and-rate-limit-f-b156efec
    type: related-to
memoryVersion: 1
---
# Desk agent model roster rules

Applies to `desk/agent_models.json` and the `model:` line in `.opencode/agents/desk-*.md` on this host.

## Providers and the picker

- The `nvidia` provider exposes 17 chat models in this install even though the picker lists fewer (qwen4-35b-a3b, inkling-2-mini/small, kimi-k3.1-pro, nemotron-3.5-bolt-e4b, minimax-m3.1-flash, nemotron-3.5-super-vl-120b-a12b, step-5-preview, glm-5.3-flash, nemotron-3.5-lightning-30b-a3b, laguna-xs-2.1, nemotron-3-ultra-550b-a55b, nemotron-3-nano-omni-30b-a3b-reasoning, plus non-chat guard/vision/translate models).
- Catalog models need NO JSON config: reference `provider/model` in the roster or agent file. Only models absent from the catalog need `provider.<id>.models` entries in `C:\Users\c_sia\.config\opencode\opencode.jsonc` (name, optional modelID/capabilities/limit).
- The `nvidia` provider is not declared in that config file; it comes from the app's connected provider state. The file declares cloudflare-workers-ai, anthropic and nim-proxy (local LiteLLM on localhost:4000).
- Grok Build subscription provider id is `grok-build` (grok-4.3/4.5/4.6/4.7 with effort variants, 4.20 reasoning/non-reasoning/multi-agent, composer-2.5-fast, base grok-build). Every roster ends with a Grok Build model as the final fallback.

## Model types that must never be in a roster

- `decision`/classification models (e.g. nvidia/nvidia/nemotron-3.5-decision-8b, nvidia/perplexity-ai/pplx-decider-v1.3) answer with probabilities and CANNOT chat or call tools. They only fit the `classify` tool or an offline ML layer.
- Tabular prediction models (Kumo Tabular/Relational) are the same category - not present in this install as of 2026-12-19.

## Rate limits (measured 2026-12-19)

- NVIDIA NIM account cap: 40 RPM. The desk is strictly sequential; the busiest 60s window over 5 days and 504 agent calls held 5 calls (3 NVIDIA-only). No throttle needed unless reviews are parallelized.
- Google free tier (operator notes): Flash ~5 RPM, 20-500 RPD shared per project, RPD resets at midnight Pacific, free-tier prompts are used for training; Flash-Lite ~15 RPM / ~500 RPD; Gemma 4 up to 14,400 RPD. Policy: Flash-Lite on light stages, Flash only as a late fallback, committee on qwen (not Gemini).
- OpenCode free-pool models cap per model and reset around 00:00 UTC; "offline" in agent-check means a fresh call fails right now, not that the model is gone.
