# sports-api

HTTP API and ingestion worker for the Portugal running calendar.

Copyright (C) 2026 pirlruc. SPDX-License-Identifier: GPL-3.0-only.

```bash
uv sync
uv run uvicorn sports_api.main:app --host 127.0.0.1 --port 8000
uv run python -m sports_api.worker
```

Copy `.env.example` to `.env` and replace `API_KEY`. The process refuses to start while the key is missing or `change-me`.
