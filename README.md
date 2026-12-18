# sports-scraper

A zero-PII catalog of road running, trail running, walking, cross-country, track, and OCR events in Portugal (Mainland Portugal, Madeira, and the Azores).

Two packages live in this repository and deploy separately:

- `api/` is the ingestion worker, PostgreSQL schema, and HTTP API (`/api/v1`, OpenAPI 1.0.0).
- `web/` is the Tailwind React web application (explorer, calendar, map, detail, `/prazos`, `/agenda`, `/submit`, and `/ops`). It talks to `api/` only over HTTP.

## Data

Municipality centroids for all 308 Portuguese municipalities (Mainland Portugal, Madeira, and the Azores) are bundled in `api/src/sports_api/data/concelhos.csv` from the Carta Administrativa Oficial de Portugal (CAOP 2025, Direção-Geral do Território, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Polygon outlines are not included.

Source eligibility, `robots.txt` / ToS reviews, opt-in Tier 1B gating (`SCRAPER_PRIVATE_NONCOMMERCIAL=true`), and permanently denied hosts are documented in [docs/sources.md](docs/sources.md).

## License

Copyright (C) 2026 pirlruc

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, version 3 of the License.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for more details.

SPDX-License-Identifier: GPL-3.0-only
