# sports-api

HTTP API and ingestion worker for the Portugal running calendar.

Copyright (C) 2026 pirlruc. SPDX-License-Identifier: GPL-3.0-only.

```bash
uv sync
uv run uvicorn sports_api.main:app --host 127.0.0.1 --port 8000
uv run python -m sports_api.worker
```

Copy `.env.example` to `.env` and replace `API_KEY`. The process refuses to start while the key is missing or `change-me`.

## Results

The calendar stores `results_url` on an event and on each distance. It does not download classifications.

`race_results` and `historical_event_stats` are written by a future athlete component. `ResultDraft` is the row that component will pass to `store_results`. The worker does not call that function, and the demo seed does not insert those rows.

`tracked_entities` is the operator watchlist. The tracked routes in this API create and list those rows. `result_links` joins a watchlist entry to a `race_results` row. That join stays empty until the athlete component writes results.
