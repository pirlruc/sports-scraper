# sports-api

HTTP API and ingestion worker for the zero-PII Portugal running and trail running catalog.

Copyright (C) 2026 pirlruc. SPDX-License-Identifier: GPL-3.0-only.

```bash
uv sync
uv run alembic upgrade head
uv run uvicorn sports_api.main:app --host 127.0.0.1 --port 8000
uv run python -m sports_api.worker
```

Copy `.env.example` to `.env` and replace `API_KEY`. The process refuses to start while the key is missing or `change-me`.

## Scope and Results Links

This service is strictly an event catalog with zero athlete or personal data. It stores external `results_url` links and `results_published_at` timestamps on events and distances so downstream services can discover published classifications without storing athlete records here.

## Optional Environment Flags

- `SCRAPER_PRIVATE_NONCOMMERCIAL=true`: enables opt-in Tier 1B adapters restricted to private/non-commercial use (see `docs/sources.md`).
- `SEARCH_API_KEY`, `SEARCH_PROVIDER` (`tavily` or `brave`), `SEARCH_MAX_QUERIES_PER_DAY` (default 20): optional search API for the weekly discovery. Nothing is sent without a key.
- `SEARCH_MAX_URLS_PER_RUN` (default 40), `SEARCH_MIN_CONFIDENCE` (default 6): limits of the weekly search discovery. `0` pages turns it off (see `docs/sources.md`).
- `LLM_DEFAULT_API_KEY`, `LLM_DEFAULT_BASE_URL`, `LLM_DEFAULT_MODEL`, `LLM_DEFAULT_DAILY_BUDGET`: enables server-side hash-cached structured extraction for unstructured race documents (`regulamento` HTML/PDF). Never exposed to browsers.

## Following Changes

`GET /api/v1/events?updated_since=` returns the races whose published facts changed. `GET /api/v1/events/changes?since=` lists single changes, oldest first.

A crawl can take minutes and commits its rows at the end, so a row can appear with a time before your last request. Ask from one hour before your last request, and skip the `id` values you already have.

A finished race keeps its row. The next edition is a new event with the same `series_key`.
