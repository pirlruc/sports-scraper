"""Source adapters. JSON and JSON-LD are preferred over HTML."""

from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError
from selectolax import lexbor

from sports_api.httpclient import FetchResult
from sports_api.sourcedocs_ld import _LD, SportsEventLd
from sports_api.textutil import kilometres_in

HTMLParser = lexbor.LexborHTMLParser
PAGE_CAP = 30

SOURCE_IDS = (
    "stopandgo",
    "lap2go",
    "acorrer",
    "xistarca",
    "atrp",
    "portugal_running",
    "racefinder",
    "islands",
)
# Fixture contract recorded 2026-12-13. Live pages are not stored.
# ATRP is the working parser. Stop and Go is a skip: its terms forbid scrapers.


class AdapterNotImplementedError(Exception):
    """The source is registered and does not yet have a parser."""


@dataclass
class DistanceDraft:
    """One distance discovered from a source."""

    name: str
    distance_km: float
    sub_discipline: str
    elevation_gain_m: int | None = None
    elevation_loss_m: int | None = None
    gpx_url: str = ""
    itra_points: int | None = None
    utmb_index_category: str = ""
    spots_remaining: int | None = None
    price_cents: int | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    phase_name: str = "Regular"


@dataclass
class EventDraft:
    """An event before it is merged into the database."""

    source_id: str
    external_id: str
    source_url: str
    name: str
    start_date: date
    event_type: str
    sub_discipline: str
    region: str
    municipality: str = ""
    district: str = ""
    end_date: date | None = None
    latitude: float | None = None
    longitude: float | None = None
    official_url: str = ""
    registration_url: str = ""
    regulamento_url: str = ""
    results_url: str = ""
    organizer_name: str = ""
    certifications: list[str] = field(default_factory=list)
    description: str = ""
    distances: list[DistanceDraft] = field(default_factory=list)


@dataclass
class ResultDraft:
    """One leaderboard row."""

    bib_number: str
    athlete_name: str
    status: str
    team_name: str = ""
    gender: str = ""
    age_category: str = ""
    overall_rank: int | None = None
    gender_rank: int | None = None
    category_rank: int | None = None
    finish_clock: str = ""
    distance_name: str = ""


class Adapter(Protocol):
    """A timing site or calendar."""

    source_id: str

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an event list.

        Args:
            page: Fetched document.

        Returns:
            Draft events.
        """
        ...


class SkipAdapter:
    """A registered source whose parser is not in this wave."""

    def __init__(self, source_id: str) -> None:
        """Remember the source id.

        Args:
            source_id: Registry key.
        """
        self.source_id = source_id

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Refuse to parse.

        Args:
            page: Unused document.

        Raises:
            AdapterNotImplementedError: Always.

        Returns:
            This method does not return.
        """
        raise AdapterNotImplementedError(self.source_id)


class AtrpAdapter:
    """ATRP calendar. iCal is preferred, then JSON-LD, then an article list.

    Fetched 2026-12-18. ``https://atrp.pt/robots.txt`` allows every path.
    The homepage footer is "Copyright ATRP". No terms-of-use page was found.
    On 2026-12-18 the remaining parser (iCal, one event page, page cap) was
    allowed for this source.
    """

    source_id = "atrp"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse an ATRP calendar page.

        Args:
            page: iCal, HTML, or a JSON document of events.

        Returns:
            Draft events.
        """
        events = _ical_events(page.body, self.source_id, page.url)
        if events:
            return events
        events = _jsonld_events(page.body, self.source_id, page.url)
        if events:
            return events
        return _article_events(page.body, self.source_id, page.url)

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse one ATRP event page.

        Args:
            page: iCal or HTML for a single event.

        Returns:
            The first draft on the page, when one exists.
        """
        found = self.discover(page)
        if not found:
            return None
        return found[0]


class StopAndGoAdapter(SkipAdapter):
    """Stop and Go is not collected.

    Fetched 2026-12-17. ``https://stopandgo.net/robots.txt`` allows event
    pages. ``https://stopandgo.net/terms`` clause 11.2 f) forbids automated
    collection: "Utilizar robots, crawlers, scrapers ou outros meios
    automatizados para aceder, recolher dados ou interagir com a Plataforma,
    sem autorização prévia e escrita". Clause 14.2 forbids copying platform
    content without prior written consent. Events are reached only through
    other calendars' links.
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("stopandgo")


class XistarcaAdapter(SkipAdapter):
    """Xistarca is not collected.

    Fetched 2026-12-17. ``https://xistarca.pt/robots.txt`` allows ``/eventos/``.
    The terms at
    ``https://xistarca.pt/termos-e-condicoes-associacao-desportiva-trilhos-do-costume``
    clause 3.1 say the site content "não podendo, por isso, ser copiado nem
    reproduzido, salvo na medida estritamente necessária para facilitar a
    leitura online". Clause 3.3 requires prior consent for any reproduction
    or publication.
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("xistarca")


class AcorrerAdapter(SkipAdapter):
    """Acorrer is not collected.

    Fetched 2026-12-17. ``https://acorrer.pt/termos-e-condicoes`` clause 7
    says the site content is property of Acorrer and "É proibida a
    reprodução, distribuição ou modificação sem autorização prévia."
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("acorrer")


class Lap2GoAdapter(SkipAdapter):
    """Lap2Go is not collected.

    Fetched 2026-12-18. ``https://lap2go.com/robots.txt`` allows event pages
    and disallows static asset folders. The only legal page is
    ``https://lap2go.com/pt/page/privacy-policy.html``, a privacy policy
    about personal data. A site with no terms-of-use page is not collected.
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("lap2go")


class PortugalRunningAdapter(SkipAdapter):
    """Portugal Running is not collected.

    Fetched 2026-12-18. ``https://www.portugalrunning.com/robots.txt`` allows
    ``User-agent: *`` on the calendar and disallows ``/?s=``,
    ``/export-events/``, and the alert subscribe routes. Named commercial
    crawlers are denied. ``/termos/``, ``/termos-e-condicoes/``, and
    ``/terms/`` return 404. The footer label "Privacidade & Termos de
    Utilização" links to ``https://www.portugalrunning.com/privacy-policy/``.
    A site with no terms-of-use page is not collected.
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("portugal_running")


class RacefinderAdapter(SkipAdapter):
    """Racefinder is not collected.

    Fetched 2026-12-18. ``https://racefinder.pt/robots.txt`` disallows filter
    query strings and allows plain pages. ``https://racefinder.pt/termos-de-uso/``
    section 7 forbids "Extrair ou recolher dados da Plataforma sem
    consentimento escrito prévio". Section 8 says users "não podem reproduzir,
    redistribuir ou explorar comercialmente qualquer conteúdo da Plataforma
    sem autorização prévia por escrito". Updated May 2026.
    """

    def __init__(self) -> None:
        """Register the source as a skip."""
        super().__init__("racefinder")


class IslandsAdapter:
    """JSON-LD watchers for Madeira and the Azores.

    ``aaram.pt`` was removed on 2026-12-17 because the name does not resolve.
    """

    source_id = "islands"

    def __init__(self, config_path: Path) -> None:
        """Load watcher URLs.

        Args:
            config_path: YAML file of regional calendars.
        """
        self.config_path = config_path

    def urls(self) -> list[str]:
        """Return configured watcher URLs.

        Returns:
            Absolute URLs.
        """
        return _watcher_urls(self.config_path.read_text(encoding="utf-8"))

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse JSON-LD from a regional calendar page.

        Args:
            page: HTML containing SportsEvent JSON-LD.

        Returns:
            Draft events.
        """
        return _jsonld_events(page.body, self.source_id, page.url)


def page_urls(first: str, total: int) -> list[str]:
    """Build a paged list and stop at the hard cap.

    Args:
        first: URL of page 1.
        total: Pages the source claims to have.

    Returns:
        At most ``PAGE_CAP`` URLs.
    """
    count = min(max(total, 0), PAGE_CAP)
    if count == 0:
        return []
    urls = [first]
    for number in range(2, count + 1):
        join = "&" if "?" in first else "?"
        urls.append(f"{first}{join}page={number}")
    return urls


def build_registry(islands_config: Path) -> dict[str, Adapter]:
    """Register every source id.

    Args:
        islands_config: Path to the island watcher file.

    Returns:
        Adapters keyed by source id.
    """
    registry: dict[str, Adapter] = {
        "atrp": AtrpAdapter(),
        "stopandgo": StopAndGoAdapter(),
        "xistarca": XistarcaAdapter(),
        "acorrer": AcorrerAdapter(),
        "lap2go": Lap2GoAdapter(),
        "portugal_running": PortugalRunningAdapter(),
        "racefinder": RacefinderAdapter(),
        "islands": IslandsAdapter(islands_config),
    }
    return registry


def _ical_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Ical events."""
    text = body.decode("utf-8", errors="replace")
    if "BEGIN:VCALENDAR" not in text:
        return []
    drafts: list[EventDraft] = []
    for block in _vevent_blocks(text):
        draft = _ical_draft(_ical_fields(block), source_id, page_url)
        if draft is not None:
            drafts.append(draft)
    return drafts


def _vevent_blocks(text: str) -> list[str]:
    """Vevent blocks."""
    blocks: list[str] = []
    current: list[str] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("BEGIN:VEVENT"):
            inside = True
            current = []
        elif line.startswith("END:VEVENT"):
            inside = False
            blocks.append("\n".join(current))
        elif inside:
            current.append(line)
    return blocks


def _ical_fields(block: str) -> dict[str, str]:
    """Ical fields."""
    fields: dict[str, str] = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.split(";", 1)[0]] = value.strip()
    return fields


def _ical_draft(fields: dict[str, str], source_id: str, page_url: str) -> EventDraft | None:
    """Ical draft."""
    name = fields.get("SUMMARY", "").strip()
    start = _ical_day(fields.get("DTSTART", ""))
    if not name or start is None:
        return None
    municipality, district = _place_pair(fields.get("LOCATION", ""))
    link = fields.get("URL", page_url)
    event_type, sub = _trail_or_road(name)
    return EventDraft(
        source_id=source_id,
        external_id=fields.get("UID", name),
        source_url=link,
        name=name,
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=_region_from_text(f"{municipality} {district} {name}"),
        municipality=municipality,
        district=district,
        official_url=link,
        certifications=["ATRP"],
        distances=_parsed_distances(name, "", sub),
    )


def _ical_day(value: str) -> date | None:
    """Ical day."""
    head = value.split("T", 1)[0]
    if len(head) != 8 or not head.isdigit():
        return None
    return date(int(head[0:4]), int(head[4:6]), int(head[6:8]))


def _place_pair(value: str) -> tuple[str, str]:
    """Place pair."""
    parts = [part.strip() for part in value.split(",") if part.strip()]
    if len(parts) >= 2:
        return parts[0], parts[1]
    if parts:
        return parts[0], ""
    return "", ""


def _trail_or_road(name: str) -> tuple[str, str]:
    """Trail or road."""
    if "trail" in name.casefold():
        return "trail", "trail"
    return "road", "road"


def _jsonld_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Jsonld events."""
    parser = HTMLParser(body)
    drafts: list[EventDraft] = []
    for node in parser.css('script[type="application/ld+json"]'):
        text = node.text(strip=True)
        if not text:
            continue
        drafts.extend(_events_from_ld(_parse_ld(text), source_id, page_url))
    return drafts


def _parse_ld(text: str) -> list[SportsEventLd]:
    """Parse ld."""
    try:
        parsed = _LD.validate_json(text)
    except ValidationError:
        return []
    if isinstance(parsed, list):
        return parsed
    return [parsed]


def _events_from_ld(items: list[SportsEventLd], source_id: str, page_url: str) -> list[EventDraft]:
    """Events from ld."""
    return [
        _sports_event(item, source_id, page_url)
        for item in items
        if item.type_name == "SportsEvent"
    ]


def _sports_event(item: SportsEventLd, source_id: str, page_url: str) -> EventDraft:
    """Sports event."""
    municipality = _locality(item)
    start = date.fromisoformat(item.startDate[:10])
    discipline = item.sport or "trail"
    event_type = "trail" if "trail" in discipline.casefold() else "road"
    sub = "trail" if event_type == "trail" else "road"
    region = _region_from_text(municipality + item.name)
    latitude, longitude = _coordinates(item)
    external = item.external_id or item.name
    return EventDraft(
        source_id=source_id,
        external_id=external,
        source_url=page_url,
        name=item.name,
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=region,
        municipality=municipality,
        official_url=item.url or page_url,
        certifications=["ATRP"] if source_id == "atrp" else [],
        distances=_parsed_distances(item.name, item.description, sub),
        latitude=latitude,
        longitude=longitude,
        description=item.description,
    )


def _locality(item: SportsEventLd) -> str:
    """Locality."""
    if item.location is None or item.location.address is None:
        return ""
    return item.location.address.addressLocality


def _coordinates(item: SportsEventLd) -> tuple[float | None, float | None]:
    """Coordinates."""
    if item.location is None or item.location.geo is None:
        return None, None
    geo = item.location.geo
    if geo.latitude is None or geo.longitude is None:
        return None, None
    return float(geo.latitude), float(geo.longitude)


def _region_from_text(value: str) -> str:
    """Region from text."""
    folded = value.casefold()
    if "madeira" in folded or "santana" in folded or "porto moniz" in folded:
        return "madeira"
    if "açor" in folded or "acor" in folded or "ponta delgada" in folded:
        return "azores"
    return "mainland"


def _article_events(body: bytes, source_id: str, page_url: str) -> list[EventDraft]:
    """Article events."""
    parser = HTMLParser(body)
    drafts: list[EventDraft] = []
    for node in parser.css("article.race"):
        name = node.css_first("h2")
        when = node.css_first("time")
        place = node.css_first(".municipality")
        if name is None or when is None:
            continue
        raw_when = when.attributes.get("datetime") or ""
        start = date.fromisoformat(raw_when[:10])
        municipality = place.text(strip=True) if place is not None else ""
        title = name.text(strip=True)
        drafts.append(
            EventDraft(
                source_id=source_id,
                external_id=title,
                source_url=page_url,
                name=title,
                start_date=start,
                event_type="trail",
                sub_discipline="trail",
                region=_region_from_text(municipality),
                municipality=municipality,
                official_url=page_url,
                certifications=["ATRP"],
                distances=_parsed_distances(title, "", "trail"),
            ),
        )
    return drafts


def _parsed_distances(name: str, description: str, sub: str) -> list[DistanceDraft]:
    """Parsed distances."""
    return [
        DistanceDraft(name=f"{km:g} km", distance_km=km, sub_discipline=sub)
        for km in kilometres_in(f"{name} {description}")
    ]


def _watcher_urls(text: str) -> list[str]:
    """Read watcher URLs from the islands file without a YAML loader."""
    found: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("url:"):
            found.append(line.split(":", 1)[1].strip())
    return found
