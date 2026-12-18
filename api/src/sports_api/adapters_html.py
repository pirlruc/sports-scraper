"""Shared HTML, Portuguese date, and document-link helpers for source adapters."""

import re
from datetime import date
from urllib.parse import urljoin

from selectolax import lexbor

from sports_api.adapters_types import DistanceDraft, EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_distance, classify_event
from sports_api.textutil import kilometres_in, normalize_name
from sports_api.urls import safe_http_url

_MONTHS = {
    "jan": 1,
    "janeiro": 1,
    "fev": 2,
    "fevereiro": 2,
    "mar": 3,
    "marco": 3,
    "abr": 4,
    "abril": 4,
    "mai": 5,
    "maio": 5,
    "jun": 6,
    "junho": 6,
    "jul": 7,
    "julho": 7,
    "ago": 8,
    "agosto": 8,
    "set": 9,
    "setembro": 9,
    "out": 10,
    "outubro": 10,
    "nov": 11,
    "novembro": 11,
    "dez": 12,
    "dezembro": 12,
}

_ISO_RE = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_DMY_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_PT_RE = re.compile(r"(?<!\d)(\d{1,2})\s*(?:de\s+)?([a-z]{3,10})\s*(?:de\s+)?(\d{4})(?!\d)")


HtmlNode = lexbor.LexborNode


def parse_pt_date(raw: str) -> date | None:
    """Parse an ISO, slash-DMY, or Portuguese month-name date string.

    Args:
        raw: Candidate date text.

    Returns:
        Parsed ``date`` or ``None``.
    """
    iso = _ISO_RE.search(raw)
    if iso:
        return _safe_date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    dmy = _DMY_RE.search(raw)
    if dmy:
        return _safe_date(int(dmy.group(3)), int(dmy.group(2)), int(dmy.group(1)))
    pt = _PT_RE.search(normalize_name(raw))
    if pt and pt.group(2) in _MONTHS:
        return _safe_date(int(pt.group(3)), _MONTHS[pt.group(2)], int(pt.group(1)))
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    """Safe date."""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def region_from_text(value: str) -> str:
    """Infer Portugal region from text.

    Args:
        value: Location or event text.

    Returns:
        ``"madeira"``, ``"azores"``, or ``"mainland"``.
    """
    folded = value.casefold()
    if any(word in folded for word in ("madeira", "santana", "funchal", "porto moniz")):
        return "madeira"
    if any(word in folded for word in ("açor", "acor", "ponta delgada", "angra")):
        return "azores"
    return "mainland"


def extract_doc_links(parser: HTMLParser, base_url: str) -> dict[str, str]:
    """Extract sanitized document, GPX, registration, and results links.

    Args:
        parser: Parsed HTML document.
        base_url: Page URL for resolving relative hrefs.

    Returns:
        Mapping of link fields.
    """
    found: dict[str, str] = {}
    for node in parser.css("a[href]"):
        href = safe_http_url(urljoin(base_url, node.attributes.get("href") or ""))
        if not href:
            continue
        label = normalize_name(f"{node.text(strip=True)} {href}")
        _classify_link(found, label, href)
    return found


_LINK_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("regulamento_url", ("regulamento",)),
    ("guia_do_atleta_url", ("guia",)),
    ("gpx_url", (".gpx", "track")),
    ("results_url", ("resultado", "classificac")),
    ("registration_url", ("inscr", "regist")),
)


def _classify_link(found: dict[str, str], label: str, href: str) -> None:
    """Classify one anchor into a catalog link field."""
    for key, keywords in _LINK_RULES:
        if key not in found and any(word in label for word in keywords):
            found[key] = href
            return


def build_distances(
    name: str, description: str, sub: str, gpx_url: str = ""
) -> list[DistanceDraft]:
    """Build distance drafts from text tokens.

    Args:
        name: Event title.
        description: Event prose.
        sub: Parent sub-discipline.
        gpx_url: Optional GPX link.

    Returns:
        Parsed distance drafts.
    """
    return [
        DistanceDraft(
            name=f"{km:g} km",
            distance_km=km,
            sub_discipline=classify_distance(name, km, sub),
            gpx_url=gpx_url,
        )
        for km in kilometres_in(f"{name} {description}")
    ]


def html_card_drafts(
    body: bytes,
    source_id: str,
    page_url: str,
    selectors: tuple[str, ...],
) -> list[EventDraft]:
    """Parse event drafts from HTML cards or list rows.

    Args:
        body: Raw HTML bytes.
        source_id: Adapter source id.
        page_url: Base page URL.
        selectors: CSS selector list for candidate event containers.

    Returns:
        List of parsed ``EventDraft`` items.
    """
    parser = HTMLParser(body)
    drafts: list[EventDraft] = []
    for selector in selectors:
        for node in parser.css(selector):
            draft = _card_to_draft(node, source_id, page_url)
            if draft is not None:
                drafts.append(draft)
        if drafts:
            return drafts
    return drafts


def make_event_draft(
    source_id: str,
    external_id: str,
    url: str,
    title: str,
    start: date,
    text: str,
    *,
    municipality: str = "",
    certifications: list[str] | None = None,
) -> EventDraft:
    """Construct a classified ``EventDraft`` from parsed HTML/JSON fields.

    Args:
        source_id: Adapter source id.
        external_id: Source-local identifier.
        url: Sanitized canonical or detail URL.
        title: Event title.
        start: Event start date.
        text: Surrounding text for modality, region, and distance hints.
        municipality: Optional municipality name.
        certifications: Optional certification labels.

    Returns:
        Populated ``EventDraft``.
    """
    event_type, sub, is_youth = classify_event(title, text)
    return EventDraft(
        source_id=source_id,
        external_id=external_id,
        source_url=url,
        name=title,
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=region_from_text(f"{municipality} {text}"),
        municipality=municipality,
        official_url=url,
        is_youth=is_youth,
        certifications=certifications or [],
        distances=build_distances(title, text, sub),
    )


def _card_to_draft(node: HtmlNode, source_id: str, page_url: str) -> EventDraft | None:
    """Convert one HTML card node into an EventDraft when title and date exist."""
    text = node.text(separator=" ", strip=True)
    start = parse_pt_date(text) if text else None
    if start is None:
        return None
    title_node = node.css_first("h2, h3, h4, .title, a") or node
    title = " ".join(title_node.text(separator=" ", strip=True).split())[:200]
    if not title:
        return None
    url = _card_url(node, page_url)
    return make_event_draft(
        source_id, url or title, url, title, start, text, municipality=_card_municipality(node)
    )


def _card_url(node: HtmlNode, page_url: str) -> str:
    """Extract sanitized card URL or fall back to ``page_url``."""
    link_node = node.css_first("a[href]") or node
    return safe_http_url(urljoin(page_url, link_node.attributes.get("href") or "")) or page_url


def _card_municipality(node: HtmlNode) -> str:
    """Extract optional municipality text from a card node."""
    loc_node = node.css_first(".municipality, .local, .location")
    return loc_node.text(strip=True) if loc_node is not None else ""


def detail_from_html(page: FetchResult, source_id: str) -> EventDraft | None:
    """Parse one HTML detail page with document link enrichment.

    Args:
        page: Fetched event detail page.
        source_id: Adapter source id.

    Returns:
        Enriched ``EventDraft`` or ``None``.
    """
    parser = HTMLParser(page.body)
    title_node = parser.css_first("h1, h2")
    title = title_node.text(strip=True) if title_node is not None else ""
    text = parser.body.text(separator=" ", strip=True) if parser.body is not None else ""
    start = parse_pt_date(text)
    if not title or start is None:
        return None
    links = extract_doc_links(parser, page.url)
    event_type, sub, is_youth = classify_event(title, text)
    return EventDraft(
        source_id=source_id,
        external_id=page.url,
        source_url=page.url,
        name=title,
        start_date=start,
        event_type=event_type,
        sub_discipline=sub,
        region=region_from_text(text),
        official_url=page.url,
        registration_url=links.get("registration_url", ""),
        regulamento_url=links.get("regulamento_url", ""),
        guia_do_atleta_url=links.get("guia_do_atleta_url", ""),
        results_url=links.get("results_url", ""),
        is_youth=is_youth,
        description=text[:1500],
        distances=build_distances(title, text, sub, gpx_url=links.get("gpx_url", "")),
    )
