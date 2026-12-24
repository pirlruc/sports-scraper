"""Shared HTML card and document-link parsing helpers for source adapters."""

from datetime import date

from selectolax import lexbor

from sports_api.adapters_dates import build_distances, parse_pt_date, region_from_text
from sports_api.adapters_lines import mark_lines, split_lines
from sports_api.adapters_races import races_from_lines
from sports_api.adapters_types import EventDraft, HTMLParser
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event
from sports_api.textutil import normalize_name
from sports_api.urls import absolute_url, safe_http_url

__all__ = [
    "HtmlNode",
    "build_distances",
    "detail_from_html",
    "extract_doc_links",
    "html_card_drafts",
    "make_event_draft",
    "node_attr",
    "node_lines",
    "node_text",
    "node_url",
    "parse_pt_date",
    "region_from_text",
]

HtmlNode = lexbor.LexborNode

_LINK_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("regulamento_url", ("regulamento",)),
    ("guia_do_atleta_url", ("guia",)),
    ("gpx_url", (".gpx", "track")),
    ("results_url", ("resultado", "classificac")),
    ("registration_url", ("inscr", "regist")),
)


def node_text(node: HtmlNode | None) -> str:
    """Return the text of a node on one line.

    Args:
        node: HTML node, or None.

    Returns:
        Text with single spaces. Empty without a node.
    """
    return "" if node is None else " ".join(node.text(separator=" ").split())


def node_attr(node: HtmlNode | None, name: str) -> str:
    """Return an attribute of a node.

    Args:
        node: HTML node, or None.
        name: Attribute name.

    Returns:
        The value. Empty without a node or attribute.
    """
    return "" if node is None else node.attributes.get(name) or ""


def node_url(node: HtmlNode | None, page_url: str) -> str:
    """Return the absolute address of a link.

    Args:
        node: Anchor, or None.
        page_url: Address of the page.

    Returns:
        The address. Empty without a link.
    """
    href = node_attr(node, "href")
    return absolute_url(page_url, href) if href else ""


def node_lines(node: HtmlNode | None) -> list[str]:
    """Return the text of a node as the lines a reader sees.

    Args:
        node: HTML node, or None.

    Returns:
        Lines that are not empty.
    """
    if node is None or node.html is None:
        return []
    page = HTMLParser(mark_lines(node.html))
    page.strip_tags(["script", "style", "template", "noscript"])
    return split_lines(page.body.text(separator="")) if page.body is not None else []


def extract_doc_links(parser: HTMLParser | HtmlNode, base_url: str) -> dict[str, str]:
    """Extract sanitized document, GPX, registration, and results links.

    Args:
        parser: Parsed document, or the part of it to read.
        base_url: Page URL for resolving relative hrefs.

    Returns:
        Mapping of link fields.
    """
    found: dict[str, str] = {}
    for node in parser.css("a[href]"):
        href = safe_http_url(absolute_url(base_url, node.attributes.get("href") or ""))
        if not href:
            continue
        label = normalize_name(f"{node.text(strip=True)} {href}")
        _classify_link(found, label, href)
    return found


def _classify_link(found: dict[str, str], label: str, href: str) -> None:
    """Classify one anchor into a catalog link field. Lists of entrants are never kept."""
    if "inscritos" in label:
        return
    for key, keywords in _LINK_RULES:
        if key not in found and any(word in label for word in keywords):
            found[key] = href
            return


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
        # A malformed link leaves no address, and two such races must not share an identity.
        external_id=external_id or f"{title}:{start.isoformat()}",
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
    return safe_http_url(absolute_url(page_url, link_node.attributes.get("href") or "")) or page_url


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
    main = parser.css_first("main, article") or parser.body
    text = node_text(main)
    start = parse_pt_date(text)
    if not title or start is None:
        return None
    links = extract_doc_links(parser, page.url)
    event_type, sub, is_youth = classify_event(title)
    races = races_from_lines(node_lines(main), start, sub) or build_distances(title, "", sub)
    for race in races:
        race.gpx_url = links.get("gpx_url", "")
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
        distances=races,
    )
