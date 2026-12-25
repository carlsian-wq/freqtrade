---
title: >-
  Dashboard Open trades table: fixed column order and profit USDC descending
  default
tags:
  - freqtrade
  - dashboard
  - streamlit
  - open-trades
lifecycle: permanent
createdAt: '2026-12-25T17:40:53.191Z'
updatedAt: '2026-12-25T17:40:57.733Z'
role: decision
alwaysLoad: false
project: github-com-carlsian-wq-freqtrade
projectName: freqtrade
relatedTo:
  - id: desk-signal-flip-skips-faded-trades-and-waits-for-a-post-ent-d155fd99
    type: related-to
  - id: desk-journal-archives-by-pacific-day-and-rules-version-v2-f3637176
    type: related-to
memoryVersion: 1
---
# Dashboard Open trades table column order and default profit sort

On 2026-12-25, the freqtrade Streamlit dashboard (`dashboard.py`, port 8510) Open trades table was changed to keep a fixed column order and default-sort by `profit USDC` descending, most profitable trade first. Committed as `398b9b15f` (`Dashboard: fix Open trades column order and default profit sort`) and pushed to `origin/develop`.

## Decision and implementation

- `desk/dashboard_view.py` defines `OPEN_COLUMNS` in the requested order: `pair`, `direction`, `leverage`, `stake`, `entry`, `current`, `stop`, `fee_be_lock`, `profit USDC`, `profit %`, `Stop R`, `R now`, `Peak R`, `Trail armed`, `liquidation`, `opened`.
- `open_frame()` returns rows sorted by rounded `profit USDC` descending with a stable sort, then selects `OPEN_COLUMNS`. Empty frames also return the same ordered columns.
- `dashboard.py` passes `column_order=OPEN_COLUMNS` and an accessible `alt` to the Open trades `st.dataframe`. Streamlit's browser-side header sorting still works when a user clicks a column.
- Updated `FT-OPERATIONS.md` (+ regenerated `FT-OPERATIONS.html`), `HANDOFF-NEW-OPERATOR.md`, and `CHANGELOG.md`. Rebuilt `C:\Users\c_sia\Documents\GitHub\desk-handoff-2026-12-13.zip`.

## Verification

- `tests/desk/test_dashboard_view.py`: tests fixed column order, descending `profit USDC` sort, and empty-frame columns. Test run passed 4 tests.
- Full desk suite passed: `.envScriptspython.exe -m pytest testsdesk -q` reported 228 passed.
- Headless Streamlit agent-API check on port 8765 confirmed the live dataframe exposes the 16-column `column_order`, `hide_index=true`, and the expected `alt`.
- The running dashboard on port 8510 reads live data; Streamlit hot reloads the code, otherwise restart the dashboard process.

## Session outcome

Both the desk fade/leverage/journal-v3 batch (`668d1f63c`) and this dashboard commit (`398b9b15f`) were pushed to `origin/develop`. The freqtrade bot was not restarted.
