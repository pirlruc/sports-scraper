# sports-scraper

A calendar of road running and trail running events in Portugal (mainland, Madeira, and the Azores).

Two packages live in this repository and deploy separately:

- `api/` is the ingestion service, PostgreSQL schema, and HTTP API.
- `web/` is the web application. It talks to `api/` only over HTTP.

## Data

Municipality centroids for mainland Portugal are computed from the Carta
Administrativa Oficial de Portugal (CAOP 2025). Fonte: Direção-Geral do
Território (DGT), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The polygon outlines are not included. The Azores and Madeira are not in that
collection.

Which calendars are collected, which are refused, and whether a public API
was found is recorded in [docs/sources.md](docs/sources.md).

## License

Copyright (C) 2026 pirlruc

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, version 3 of the License.

This program is distributed in the hope that it will be useful, but WITHOUT
ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for
more details.

SPDX-License-Identifier: GPL-3.0-only
