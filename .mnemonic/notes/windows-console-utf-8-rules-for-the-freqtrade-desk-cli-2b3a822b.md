---
title: Windows console UTF-8 rules for the freqtrade desk CLI
tags:
  - freqtrade
  - utf-8
  - windows
  - encoding
  - powershell
lifecycle: permanent
createdAt: '2026-12-14T02:46:45.476Z'
updatedAt: '2026-12-14T02:46:46.132Z'
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: freqtrade-ai-perps-desk-build-state-b2b3ed4d
    type: related-to
memoryVersion: 1
---
# Windows console UTF-8 rules

The desk CLI crashed with `UnicodeEncodeError: 'charmap' codec can't encode character '\u2011'` because the Windows console uses cp1252 and agent text contained a non-breaking hyphen. The analysis was already journaled; only the print failed.

Rules to prevent it:

- Any new CLI entry point forces UTF-8 output first:

```python
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")
```

- Capture subprocess output with `encoding="utf-8", errors="replace"` (agent_runner already does).
- Read and write files with an explicit `encoding="utf-8"`.
- Keep `.ps1` scripts ASCII-only: smart quotes, en/em dashes and ellipsis break PowerShell parsing.
- Use `ensure_ascii=True` for JSON printed to the console.
- LLM and agent output is the main source of exotic characters - treat it as untrusted text when printing.

Implemented in `desk/__main__.py` (2026-12-13).
