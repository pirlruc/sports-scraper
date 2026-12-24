# sports-scraper

A zero-PII catalog of road running, trail running, walking, cross-country, track, and OCR events in Portugal (Mainland Portugal, Madeira, and the Azores).

Two packages live in this repository and deploy separately:

- `api/` is the ingestion worker, PostgreSQL schema, and HTTP API (`/api/v1`, OpenAPI 1.9.0).
- `web/` is the Tailwind React web application (explorer, calendar, map, detail, `/prazos`, `/agenda`, `/submit`, `/ops`, `/creditos`, and the correction page `/events/<id>/editar`). It talks to `api/` only over HTTP.

## Data

Municipality centroids for all 308 Portuguese municipalities (Mainland Portugal, Madeira, and the Azores) are bundled in `api/src/sports_api/data/concelhos.csv` from the Carta Administrativa Oficial de Portugal (CAOP 2025, Direção-Geral do Território, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Polygon outlines are not included.

Source eligibility, `robots.txt` / ToS reviews, opt-in Tier 1B gating (`SCRAPER_PRIVATE_NONCOMMERCIAL=true`), and permanently denied hosts are documented in [docs/sources.md](docs/sources.md).

The photo of each municipality comes from Wikimedia Commons under CC0, the public domain, CC BY, or CC BY-SA. The app serves its own copies from `web/public/places/`, so a visitor makes no request to Wikimedia, and `/creditos` names every author, licence, and source. `api/scripts/place_photos.csv` holds the chosen file of each municipality. To change one, edit its line, delete its picture, and run `uv run python -m scripts.make_place_images` in `api/`.

## Corrections by the operator

Choose the padlock in the header, enter the operator key (`API_KEY`), and choose "Editar" on any race. The edit page leads back to the list you came from. Each field that you change is locked: the sources no longer change it until you choose "Soltar". The key stays in memory, so a reload forgets it.

With a model for the regulations, the page can also read them, from the stored link or from a PDF. The text goes to the configured provider. The answer is a proposal: nothing is saved until you accept it and save. Scanned PDFs without text cannot be read. Each reading counts towards the daily budget of that use.

The model must quote the document for every fact it proposes, and the server drops any fact whose quote it cannot find in the text. Each proposal shows its quote, so you can check it before you accept it. 

`/ops` has four tabs: "Resumo" (what waits, recent failures, and the state of the sources), "Por rever" (submissions, possible duplicates, and races to check), "Recolha" (start a crawl, and what the last ones did), and "Modelos" (see below).

"Por rever" lists the upcoming races without distances or prices, or with facts read by a model, with links to open or correct each one.

## Language models

Three uses can each have their own provider, model, key, and daily budget:

| Use | Variables in `.env` | What it reads | Suggested model |
|-----|---------------------|---------------|-----------------|
| `worker` | `LLM_WORKER_*` | Every new or changed race page of a crawl, once | `gemini-3.1-flash-lite` or `claude-haiku-5-5` |
| `analysis` | `LLM_REGULAMENTO_*` | The regulations of one race, when the operator asks | `gemini-helium` or `claude-sonnet-5-6` |
| `prefill` | `LLM_PREFILL_*` | A page that a visitor pastes in `/submit` | `gemini-3.1-flash-lite` or `claude-haiku-5-5` |

`LLM_DEFAULT_*` serves every use that has no variables of its own, so one key is enough for all three. A use with another provider needs its own model and key: the default key is never sent to another provider. The key of one use serves only that use. The names from before 1.8.0, `LLM_*` and `LLM_ANALYSIS_*`, still work.

Choose them in `/ops/modelos`, or in `.env` (see [.env.example](.env.example)). A choice stored by the operator comes first and needs no restart. Its key is encrypted with `SETTINGS_KEY`, never leaves the server again except to its provider, and is not used for another provider. Gemini counts its quota per Google Cloud project, so a key that must be limited on its own comes from its own project. Back up `SETTINGS_KEY` apart from the database: without it the stored keys cannot be read, and the server uses `.env` again.

As soon as the `worker` use has a key, a crawl sends race pages to that provider. The model fixes the spelling of names, adds the village and the named circuits, and fills facts that the rules missed. It cannot rename a race, every other fact needs a quote from the page, and fields that you corrected stay. When the call fails or the budget is spent, the result of the rules stays and the page is tried again later.

## Submitting a race

`/submit` sends a race for the operator to approve in `/ops`. Paste the address of the race page and the form fills in what the page states; check it before sending. The page is read with the crawler's rules. When those miss the day or the town and a model is configured, the model reads the page too, and that counts towards a small budget of its own. Anyone who can open the app can do this, at most 5 times a minute per client, so keep the app unpublished until a login is required (RACE-037).

## Privacy

The app sends no data to a third party until the reader asks. The map is the one exception: tiles come from
`tile.openstreetmap.org`, and the browser asks that host only after "Mostrar mapa" is pressed. The host learns the
address of the reader and the area on screen. The page keeps two values in the browser: the saved races and the theme
(`docs/ai-agent-handoff.md` lists them).

## Test deployment on a virtual machine

`docker-compose.prod.yml` runs the published images on one machine, such as a Google Cloud VM. There is no login yet ([RACE-037](docs/issues.yml)), so the file publishes only the web app, and only on `127.0.0.1` of the machine. Do not add a firewall rule for it, and do not change that address: everyone who reaches the port can read the catalog.

1. Create a VM with at least 2 GB of memory, a persistent disk, and [Docker Engine with Compose](https://docs.docker.com/engine/install/) started at boot. The containers may use up to 1.7 GB together.
2. Copy `docker-compose.prod.yml`, `.env.example`, and the `scripts/` folder to one folder on the VM. Rename the second to `.env`, and replace `POSTGRES_PASSWORD` and `API_KEY` with long random values. The password goes into an address, so use letters and digits only (`openssl rand -hex 24`). Download `release.env` from the GitHub release you want to run. It holds `SPORTS_VERSION` and the digests of both images, which the release writes itself, and the file pins every image by digest. Tell Compose to read both files: `export COMPOSE_ENV_FILES=.env,release.env`.
3. The images are private. Sign in once with a GitHub token that only has `read:packages`: `docker login ghcr.io -u <github user>`.
4. Start it, and wait until every container is healthy:

   ```bash
   docker compose -f docker-compose.prod.yml up -d --wait
   ```

5. On your own computer, open a tunnel, then open `http://localhost:8080`:

   ```bash
   gcloud compute ssh <vm> -- -N -L 8080:127.0.0.1:8080
   ```

To upgrade, make a backup, download the `release.env` of the new release over the old one, and run step 4 again. The `migrate` container updates the database first.

### Backup and restore

`scripts/backup.sh` and `scripts/restore.sh` are the runbook, and two checks keep them honest: `scripts/check-backup.sh` checks that both name the same stores and cover every volume of the Compose files, and `scripts/restore-check.sh` restores a backup of the seeded stack into an empty one and compares the rows of every table. Their comments say what each one does. The catalog (`sports_pg`) is backed up as a logical dump. `sports_cache` holds downloaded pages and the worker heartbeat and is not backed up, because the worker fetches the pages again. Make a backup once a day and copy it off the VM, so at most one day is lost. A restore takes a few minutes.

```bash
sh scripts/backup.sh backups
# Restore: stop the writers, restore, and start again. --force replaces a database that holds rows.
docker compose -f docker-compose.prod.yml stop web worker api
sh scripts/restore.sh --force backups/sports-<time>.dump
docker compose -f docker-compose.prod.yml up -d --wait
```

A restore must not disable triggers. The change feed relies on the triggers of the schema, and a restore with triggers off keeps the provisional feed values that the triggers would have replaced. `restore.sh` never passes `--disable-triggers`, and the check fails if a script does.

## License

Copyright (C) 2026 pirlruc

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, version 3 of the License.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for more details.

SPDX-License-Identifier: GPL-3.0-only
