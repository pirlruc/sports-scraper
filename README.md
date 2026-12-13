# sports-scraper

A calendar of road running and trail running events in Portugal (mainland, Madeira, and the Azores).

Two packages live in this repository and deploy separately:

- `api/` is the ingestion service, PostgreSQL schema, and HTTP API.
- `web/` is the web application. It talks to `api/` only over HTTP.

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
