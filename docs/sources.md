# Sources

Which Portuguese running and trail calendars this service collects, the legal and
technical basis for each decision, and the runtime tier gates. All source pages
listed below were audited on 2026-12-18 unless otherwise noted.

## Scope, License & Premises

- **License:** `GPL-3.0-only` (kept to preserve copyleft; Tier 1B sources with
  non-commercial / no-redistribution restrictions remain disabled by default).
- **Zero-PII premise:** Athlete names, registrant lists, start lists, and
  classified results are never scraped or stored (`SafeClient` blocks GDPR paths
  such as `/inscritos`, `/participantes`, `/atletas`, `/startlist`, `/results`,
  `/resultados`, `/classificacoes`). Only factual event metadata, `results_url`,
  and `results_published_at` are kept.
- **Technical controls:** Every outbound request enforces `http`/`https`, global
  IP pinning, `User-Agent: sports-scraper/1.0`, `robots.txt` compliance,
  `TDM-Reservation: 1` / `/.well-known/tdmrep.json` checks, polite rate limits
  (`>= 3s` + jitter), and `PAGE_CAP = 30`.

## Tier 1A — Enabled by Default

Permissive or factual organizer/federation/timing sources with no `robots.txt`
blocks on calendar/event pages:

| Source ID | Platform | Parsing Strategy | Notes |
|---|---|---|---|
| `atrp` | ATRP | iCal (`?ical=1`), JSON-LD, HTML fallback | `robots.txt` allows all; factual federation calendar |
| `islands` | Madeira & Azores watchers | JSON-LD + HTML card fallback | `aaram.pt` removed 2026-12-17 (NXDOMAIN) |
| `lap2go` | Lap2Go | JSON-LD + HTML event cards/detail | `robots.txt` allows event pages; factual metadata only |
| `trilhoperdido` | Trilho Perdido | ASP.NET/HTML event cards + detail | Factual metadata + regulamento links |
| `recordepessoal` | Recorde Pessoal | ASP.NET/HTML event cards + detail | Shares ASP.NET/card parsing patterns |
| `xistarca` | Xistarca | WordPress REST JSON + JSON-LD + HTML | `robots.txt` allows `/eventos/` |
| `fpatletismo` | FPA (Federação Portuguesa de Atletismo) | TablePress HTML + JSON-LD | Official federation calendar |

## Tier 1B — Opt-in (`SCRAPER_PRIVATE_NONCOMMERCIAL=true`)

Disabled by default (`SCRAPER_PRIVATE_NONCOMMERCIAL=false`). When disabled, the
worker performs **zero** HTTP requests to these hosts:

| Source ID | Platform | Basis for Gating |
|---|---|---|
| `portugal_running` | Portugal Running | Disallows `/export-events/` and named crawlers in `robots.txt`; private/non-commercial use only |
| `aminhacorrida` | A Minha Corrida | Terms allow links/short quotes with attribution; gated for private non-commercial deployments |
| `acorrer` | Acorrer | Terms restrict reproduction; gated for private non-commercial deployments |

## Excluded & Denied (`DENY_HOSTS`)

Never contacted by `SafeClient` or the worker:

| Host / Source | Reason |
|---|---|
| `stopandgo.net`, `results.stopandgo.pro`, `resultados.stopandgo.pro` | Terms clauses 11.2 f) and 14.2 explicitly forbid automated collection and copying without contract; TDM reserved |
| `racefinder.pt` | Terms sections 7 & 8 explicitly forbid automated data extraction/reproduction |
| `worldsmarathons.com` | Terms clause 14 reserves compilation rights to World's Sports Group AB |
| `running.life`, `ahotu.com` | Commercial aggregator compilations excluded |
| `aaram.pt` | Domain does not resolve (removed 2026-12-17) |
