# Sources

Which calendars this service collects, and the legal page behind that
decision. Pages below were read on 2026-12-18 unless a row names another
date. A privacy policy is not a terms-of-use page. A site is not
collected unless its terms, or a privacy policy, allow copying partial
event fields such as the date, the place, the price, and the URL. Copying
only those fields, including for a non-commercial sports team, is still
copying when the clause forbids extraction or reproduction.

The API notes are in this file. They are an input to the same decision, so
a second document would repeat these rows.

Personal data from public pages, including registrant and athlete names, is
not collected from any source. Result pages are stored as links.

## Collected

| Source | What was found | Decision |
|---|---|---|
| ATRP | `https://atrp.pt/robots.txt` allows every path. The homepage footer is "Copyright ATRP". No terms-of-use link was found on that homepage. | Collected. iCal is the preferred parser, then JSON-LD, then an article list. One event page can be read after the list. List paging stops at 30. |
| Islands | JSON-LD watchers for Madeira and the Azores. `aaram.pt` was removed on 2026-12-17 because the name does not resolve. | Kept. Terms for those regional sites were not re-read in this pass. |

## Not collected

| Source | Where the limit is written | Why |
|---|---|---|
| Lap2Go | [Privacy policy](https://lap2go.com/pt/page/privacy-policy.html) | No terms-of-use page. That privacy policy covers personal data. It does not allow copying event fields. |
| Portugal Running | [Privacy policy](https://www.portugalrunning.com/privacy-policy/). [`/termos/`](https://www.portugalrunning.com/termos/) returns 404. | The footer label links to the privacy policy. That page does not allow copying event fields. Robots also disallow [`/export-events/`](https://www.portugalrunning.com/robots.txt). |
| Stop and Go | [Terms, clause 11.2 f) and 14.2](https://stopandgo.net/terms). [Dados e API](https://stopandgo.net/help/data). | Automated collection and copying need prior written permission. The data page says automatic copying into another site is not allowed without a contract. |
| Xistarca | [Terms, clauses 3.1 and 3.3](https://xistarca.pt/termos-e-condicoes-associacao-desportiva-trilhos-do-costume) | Copying is limited to what is strictly necessary to read the page online. Any reproduction or publication needs prior consent. |
| Acorrer | [Terms, clause 7](https://acorrer.pt/termos-e-condicoes) | Reproduction, distribution, or modification needs prior permission. |
| Racefinder | [Terms, sections 7 and 8](https://racefinder.pt/termos-de-uso/) | Extracting or collecting data, and reproducing platform content, need prior written consent. Updated May 2026. |
| World's Marathons | [Terms of Service, clause 14](https://help.worldsmarathons.com/article/44-terms-of-service) | Data compilations on the site are the property of World's Sports Group AB or its content suppliers. Last update 13 June 2024. |
| Recorde Pessoal | [Privacy policy](https://www.recordepessoal.pt/politica-de-privacidade) | No terms-of-use page. That privacy policy does not allow copying event fields. |
| Trilho Perdido | [Condições e pagamentos](https://www.trilhoperdido.com/Condicoes-e-pagamentos) | Those conditions govern buying an inscription. The same page says "Todos os direitos reservados". They do not allow copying event fields. |
| A Minha Corrida | [Termos de Utilização, section 2](https://aminhacorrida.pt/termos-de-utilizacao/) | Sharing a link or a short quote with attribution is allowed. The page does not allow copying event fields. Updated 20 April 2026. |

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
