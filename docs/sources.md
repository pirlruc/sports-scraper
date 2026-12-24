# Sources

Which Portuguese running and trail calendars this service collects, the legal and
technical basis for each decision, and the runtime tier gates. All source pages
listed below were audited on 2026-12-19 unless otherwise noted.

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
  (`>= 3s` + jitter), and `PAGE_CAP` (20 calendar pages per source).

## Tier 1A — Enabled by Default

Organizers, federations, and timing sites with public calendars, no `robots.txt`
block on them, no TDM reservation, and no terms that restrict reading facts:

| Source ID | Platform | What is read | Notes |
|---|---|---|---|
| `atrp` | ATRP | iCal, JSON-LD, or cards | The calendar had no future event on the audit date. The feed is then blank, so the calendar page is read |
| `lap2go` | Lap2Go | Single list page, then event pages | Most of the list is past races |
| `trilhoperdido` | Trilho Perdido | Numbered list pages, then event pages | `robots.txt` refuses the regulamento files, so they are linked and not read |
| `recordepessoal` | Recorde Pessoal | Trail and athletics lists, then event pages | Cycling is left out |
| `xistarca` | Xistarca | Season page, then event pages | The WordPress API only has post dates, so it is not used |
| `werun` | WeRun / WeTiming | Event cards, then event pages | No `robots.txt` and no terms page. Dates have no year |
| `runporto` | Runporto | The calendar page of the year | The event list has no dates |
| `maratonaclube` | Maratona Clube de Portugal | Race slider, one page per weekend, then race pages | All races are in Lisbon |
| `aaporto` | Associação de Atletismo do Porto | Season table | No event pages. Races abroad are left out |
| `aaalgarve` | Associação de Atletismo do Algarve | Event cards, then event pages | Postponed races are left out until they have a date |
| `adac` | Associação Distrital de Atletismo de Coimbra | Home page and event list, then event pages | Other months need a form post, so coverage is partial |
| `aamadeira` | Associação de Atletismo da Região Autónoma da Madeira | JSON-LD, month by month | The organizer is typed as a person, so it is not stored |
| `islands` | Sites in `islands.yml` | The announced date of single-race sites | `aaram.pt` removed 2026-12-17 (no DNS) |

Event pages of several of these sites link a list of entrants. Those links are
never followed or stored.

## Search Discovery (`search_discovery`)

Once a week the worker looks for races that none of these calendars carries. It
starts from three places, and needs no key:

1. The home pages of sites that stored races link to, and at most five race links on each.
2. The sitemaps of the Tier 1A sources, limited to the folders that hold their race pages.
3. The pages of races it found before, which are read again.

Every page goes through the same client as the calendars, so `robots.txt`, TDM
reservations, the deny list, and the Tier 1B opt-in apply. A page is kept only when
it announces **one** race with a future date and a Portuguese municipality, and
scores at least `SEARCH_MIN_CONFIDENCE` points out of 10. `SEARCH_MAX_URLS_PER_RUN`
limits the new pages of a run, and 0 turns discovery off.

- A page that lists several races is turned down. It may be the work of another calendar.
- Names of people and organizers are never taken, and the page text is not stored.
- A page never changes a race that a calendar lists. When a calendar starts to list a
  discovered race, the calendar takes it over.
- The address of a rejected page is not stored. A SHA-256 digest keeps it from being
  read again for 28 days. `/ops` counts the rejections by reason.

### With a Search API

With `SEARCH_API_KEY`, the run also asks an official search API for pages such as
`trail Viseu março 2027 inscrições regulamento`. The queries rotate over 20 regions, the
next four months, and three modalities. Search engines are never scraped.

| Provider | Terms, read on 2026-12-19 | What is kept |
|---|---|---|
| `tavily` (default) | [Storing results is allowed](https://help.tavily.com/articles/1612400809-storing-caching-retaining-output) | Query text, counts, and digests of rejected pages |
| `brave` | [Only transient storage](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service) | Query text and counts |

Result lists, titles, and excerpts are never stored. A race that passes the checks is
stored from the page of the organizer, which the worker reads itself. Read the current
terms again before you enable a key.

`SEARCH_MAX_QUERIES_PER_DAY` is a hard limit. Each query is recorded before it is sent,
so a restart cannot spend the budget twice. A refused key or a used-up plan ends the
search of that run with a warning, and the rest of the run goes on.

When a language model is configured, it can name the day or the town of a page that the
rules could not read. The answer counts only when the page itself states both.

## Tier 1B — Opt-in (`SCRAPER_PRIVATE_NONCOMMERCIAL=true`)

Disabled by default (`SCRAPER_PRIVATE_NONCOMMERCIAL=false`). When disabled, the
worker performs **zero** HTTP requests to these hosts. The HTTP client refuses
them, so a redirect or a linked document cannot reach them either:

| Source ID | Platform | Basis for Gating |
|---|---|---|
| `fpatletismo` | Portal of the Federação Portuguesa de Atletismo | The terms prohibit reproduction, distribution, and commercial use without written permission. Until 2026-12-19 this id read `fpatletismo.pt/calendario`, which has no calendar |
| (no source) | `fpacompeticoes.pt`, the competition app of the same federation | Reached through links of open sources. Gated with the portal, because the same body runs it |
| `all4running` | All4Running | The terms prohibit copying and redistribution |
| `portugal_running` | Portugal Running | Disallows `/export-events/` and named crawlers in `robots.txt`; private/non-commercial use only. Read since 2026-12-24 from the calendar and twelve month pages. The prices in its structured data ignore the phases, so they are not stored |
| `aminhacorrida` | A Minha Corrida | Terms allow links/short quotes with attribution; gated for private non-commercial deployments. Read since 2026-12-24 from `/api/races`, the public list that its calendar loads: one request, with every race |
| `acorrer` | Acorrer | Terms restrict reproduction; gated for private non-commercial deployments. Its calendar is built by a script, so no race is found (checked 2026-12-24) |

## Checked and Not Added

| Site | Verdict on 2026-12-19 |
|---|---|
| `aalisboa.com.pt` | Home page is 22 MB, over the 2 MB limit |
| `aabraga.pt` | Calendar is built by a script, and the page has no dates |
| `aal.pt`, `visitazores.com` | Refuse automated requests (403) |
| `fullsport.pt` | Out of service (503) |
| `epictrailrunazores.com`, `funchalmarathon.com` | Refuse automated requests (403) or fail (520) |
| `offcronics.pt` | Domain does not resolve |
| `madeiratrail.com`, Maxi-Race Madeira | No dated race |
| `aab.pt`, `aac.pt` | Unrelated organizations |

Azores coverage stays thin: the only dated source found is the national portal,
which is opt-in.

## Excluded & Denied (`DENY_HOSTS`)

Never contacted by `SafeClient` or the worker:

| Host / Source | Reason |
|---|---|
| `stopandgo.net`, `results.stopandgo.pro`, `resultados.stopandgo.pro` | Terms clauses 11.2 f) and 14.2 explicitly forbid automated collection and copying without contract; TDM reserved |
| `racefinder.pt` | Terms sections 7 & 8 explicitly forbid automated data extraction/reproduction |
| `worldsmarathons.com` | Terms clause 14 reserves compilation rights to World's Sports Group AB |
| `running.life`, `ahotu.com` | Commercial aggregator compilations excluded |
| `aaram.pt` | Domain does not resolve (removed 2026-12-17) |
