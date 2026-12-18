# Sources

Which calendars this service collects, and the legal page behind that
decision. Pages below were read on 2026-12-18 unless a row names another
date. A privacy policy is not a terms-of-use page. A site with no
terms-of-use page is not collected.

The API notes are in this file. They are an input to the same decision, so
a second document would repeat these rows.

Personal data from public pages, including registrant and athlete names, is
not collected from any source. Result pages are stored as links.

## Collected

| Source | What was found | Decision |
|---|---|---|
| ATRP | `https://atrp.pt/robots.txt` allows every path. The homepage footer is "Copyright ATRP". No terms-of-use link was found on that homepage. | The JSON-LD and article parser is already in the tree. It was not extended. |
| Islands | JSON-LD watchers for Madeira and the Azores. `aaram.pt` was removed on 2026-12-17 because the name does not resolve. | Kept. Terms for those regional sites were not re-read in this pass. |

## Not collected

| Source | Legal page | Why |
|---|---|---|
| Lap2Go | [Privacy policy](https://lap2go.com/pt/page/privacy-policy.html) | Robots allow event pages. No terms-of-use page. The privacy policy covers personal data and the organizers who use Lap2Go for inscriptions and timing. |
| Portugal Running | [Privacy policy](https://www.portugalrunning.com/privacy-policy/) | Robots allow the public calendar and disallow `/?s=`, `/export-events/`, and the alert subscribe routes. `/termos/`, `/termos-e-condicoes/`, and `/terms/` return 404. The footer label "Privacidade & Termos de Utilização" links to the privacy policy. |
| Stop and Go | [Terms](https://stopandgo.net/terms), read 2026-12-17 | Clause 11.2 f) forbids automated collection without prior written permission. Clause 14.2 forbids copying platform content without that permission. |
| Xistarca | [Terms](https://xistarca.pt/termos-e-condicoes-associacao-desportiva-trilhos-do-costume), read 2026-12-17 | Clause 3.1 allows copying only as strictly necessary to read the page online. Clause 3.3 requires prior consent for any reproduction or publication. |
| Acorrer | [Terms](https://acorrer.pt/termos-e-condicoes), read 2026-12-17 | Clause 7 forbids reproduction, distribution, or modification without prior permission. |
| Racefinder | [Terms](https://racefinder.pt/termos-de-uso/), updated May 2026 | Section 7 forbids extracting or collecting data without prior written consent. Section 8 forbids reproducing or redistributing platform content without prior written permission. |
| World's Marathons | [Terms of Service](https://help.worldsmarathons.com/article/44-terms-of-service), last update 13 June 2024 | Clause 14 says all website content, including data compilations, is the property of World's Sports Group AB or its content suppliers and is protected by intellectual-property law. Robots allow `User-agent: *` and publish sitemaps. Not added to the registry. |
| Recorde Pessoal | [Privacy policy](https://www.recordepessoal.pt/politica-de-privacidade) | Robots disallow `/admin/` only. No terms-of-use page was found. The homepage links the privacy policy. Not added to the registry. |
| Trilho Perdido | [Condições e pagamentos](https://www.trilhoperdido.com/Condicoes-e-pagamentos) | Those conditions govern buying an inscription. They do not grant a right to copy the calendar. The footer says "Todos os direitos reservados". Robots disallow `/admin/` only. Not added to the registry. |
| A Minha Corrida | [Termos de Utilização](https://aminhacorrida.pt/termos-de-utilizacao/), updated 20 April 2026 | Section 2 says the site content is the property of A Minha Corrida or licensed partners. Sharing a link or a short quote with attribution is allowed. Copying or modifying content for commercial purposes requires written permission. Not added to the registry. |

## Where the A Minha Corrida calendar comes from

The calendar page says "Dados do calendário d'A Minha Corrida" and asks the
reader to confirm dates on each organizer's own page. Section 4 of the terms
says A Minha Corrida publicizes races whose organization belongs to third
parties. The map uses approximate municipality centres and says the outlines
come from official DGT municipalities, with Natural Earth cartography hosted
on the portal. That is the map geometry, not the list of races.

The privacy policy for the mobile app, updated 9 November 2026, says the app
reads and updates the calendar over HTTPS on `aminhacorrida.pt`. No developer
documentation or price list for that API was published.

## APIs

No platform below published a free tier and a paid tier for calendar data.

| Platform | What is offered |
|---|---|
| Stop and Go | [Dados e API](https://stopandgo.net/help/data). Public pages may be read and links may be shared. Automatic copying into another site needs a contract. The price depends on volume and use, and Stop and Go answers with a proposal. No tier table is published. Text and data mining is reserved. Automated access outside that contract is blocked. |
| World's Sports Group | [Platform](https://www.worldssportsgroup.com/platform) says partner APIs and structured event data power integrations. [Partners](https://www.worldssportsgroup.com/partners) describes organizers, destinations, brands, wearables, and registration-system partners. No price tiers. Access is "Partner with us". |
| Recorde Pessoal | [Serviços](https://www.recordepessoal.pt/servicos) describes an inscription platform and an organizer backoffice that can export that organizer's own event. That is not a public calendar API. |
| Trilho Perdido | [Tabela de preços](https://www.trilhoperdido.com/tabela-precos-servicos) prices organizer services: inscriptions, bibs, shirts, timing, and equipment rental, banded by inscription count. The page does not mention an API. |
| Portugal Running | Robots disallow `/export-events/`. No developer API page was found. |
| Lap2Go, ATRP, Racefinder, Xistarca, Acorrer, A Minha Corrida | No public developer API with published tiers was found on the pages read above. ATRP event pages can expose an iCal link. That export was not adopted. |
