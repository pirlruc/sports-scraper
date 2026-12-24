"""Merge helpers for combining incoming EventDraft fields into stored Events."""

from datetime import UTC, datetime

from sports_api.adapters import EventDraft
from sports_api.attributes import competitions_in_name, timing_of_source
from sports_api.circuits import circuits_in
from sports_api.editions import edition_and_key
from sports_api.gazetteer import fill_missing, lookup
from sports_api.modalities import DEFAULT_TYPE
from sports_api.models import Event
from sports_api.pipeline_status import source_says_cancelled
from sports_api.textutil import normalize_name
from sports_api.urls import safe_http_url

TIMING_SOURCES = frozenset({"stopandgo", "lap2go", "acorrer", "xistarca"})


def price_span(draft: EventDraft) -> tuple[int | None, int | None]:
    """Return min and max price in cents across all distance tiers.

    Args:
        draft: Parsed event draft.

    Returns:
        Tuple of ``(min_cents, max_cents)``.
    """
    cents: list[int] = []
    for item in draft.distances:
        if item.windows:
            cents.extend(tier.price_cents for tier in item.windows)
        elif item.price_cents is not None:
            cents.append(item.price_cents)
    if not cents:
        return None, None
    return min(cents), max(cents)


def merge_search_text(existing: str, draft: EventDraft) -> str:
    """Merge search tokens from existing text and incoming draft without losing prior terms.

    Args:
        existing: Existing search text.
        draft: Incoming event draft.

    Returns:
        Combined token string.
    """
    tokens = existing.split()
    incoming = normalize_name(
        " ".join(
            [
                draft.name,
                draft.locality,
                draft.municipality,
                draft.district,
                draft.organizer_name,
            ]
        )
    ).split()
    for token in incoming:
        if token and token not in tokens:
            tokens.append(token)
    return " ".join(tokens)


def coords_precision(had_exact: bool, lat: float | None, lon: float | None) -> str:
    """Return the coordinate precision label for stored coordinates.

    Args:
        had_exact: Whether coordinates came from the source rather than gazetteer.
        lat: Latitude or None.
        lon: Longitude or None.

    Returns:
        One of ``"exact"``, ``"municipality"``, or ``"none"``.
    """
    if lat is None or lon is None:
        return "none"
    return "exact" if had_exact else "municipality"


def merge_event_draft(event: Event, draft: EventDraft) -> None:
    """Merge incoming draft fields into an existing Event.

    Args:
        event: Stored event row.
        draft: Incoming event draft.
    """
    if draft.start_date.year != event.edition_year:
        # The same page now announces the next edition. What scored last year may not score now.
        event.edition_number = None
        event.competitions = []
        event.circuits = []
    if event.source_count <= 1:
        _adopt_identity(event, draft)
    _merge_attributes(event, draft)
    if draft.certifications:
        event.circuits_and_certifications = sorted(
            set(event.circuits_and_certifications) | set(draft.certifications)
        )
    if draft.source_id in TIMING_SOURCES:
        _copy_timing(event, draft)
    _merge_links(event, draft)
    _merge_text(event, draft)
    event.last_seen_at = datetime.now(UTC)
    event.start_date = draft.start_date
    event.end_date = draft.end_date or draft.start_date
    event.edition_year = draft.start_date.year
    _apply_prices(event, draft)
    _settle_status(event, draft)
    _update_coords_precision(event, draft)


def _settle_status(event: Event, draft: EventDraft) -> None:
    """Cancel a race when its source says so, and open one that is listed for a coming day."""
    if source_says_cancelled(draft):
        event.status = "cancelled"
    elif event.status == "unconfirmed" or _runs_again(event):
        event.status = "upcoming"


def _runs_again(event: Event) -> bool:
    """Return whether a race that was marked as over now ends today or later."""
    last_day = event.end_date or event.start_date
    return event.status == "completed" and last_day >= datetime.now(UTC).date()


def _merge_attributes(event: Event, draft: EventDraft) -> None:
    """Fill the facts that the name, the source, and the results link give."""
    edition, key = edition_and_key(draft.name)
    event.series_key = event.series_key or key
    event.edition_number = event.edition_number or edition
    event.competitions = sorted({*event.competitions, *competitions_in_name(draft.name)})
    event.circuits = sorted({*event.circuits, *draft.circuits, *circuits_in(draft.name)})
    event.timing_provider = _keep(
        event.timing_provider, timing_of_source(draft.source_id, draft.results_url)
    )


def _merge_text(event: Event, draft: EventDraft) -> None:
    """Fill blank text fields and extend the search text."""
    event.organizer_name = _keep(event.organizer_name, draft.organizer_name)
    event.is_youth = event.is_youth or draft.is_youth
    event.district = _keep(event.district, draft.district)
    event.municipality = _keep(event.municipality, draft.municipality)
    if draft.municipality == event.municipality:
        event.locality = _keep(event.locality, draft.locality)
    event.search_text = merge_search_text(event.search_text, draft)


def _adopt_identity(event: Event, draft: EventDraft) -> None:
    """Follow the only source when it corrects a name, type, or place."""
    held = event.locked_fields
    renamed = bool(draft.name) and draft.name != event.name and "name" not in held
    if renamed:
        event.name = draft.name
        event.normalized_name = normalize_name(draft.name)
        edition, event.series_key = edition_and_key(draft.name)
        event.edition_number = edition or event.edition_number
        event.search_text = ""
    if renamed or draft.event_type != DEFAULT_TYPE:
        # An unchanged name that says nothing about the type cannot undo what a document said.
        event.event_type = draft.event_type
        event.sub_discipline = draft.sub_discipline
    if "place" not in held:
        _adopt_place(event, draft)


def _adopt_place(event: Event, draft: EventDraft) -> None:
    """Follow the only source to another town, but not from a known town to an unknown place."""
    is_vague = lookup(event.municipality) is not None and lookup(draft.municipality) is None
    if draft.municipality and not is_vague:
        if draft.municipality != event.municipality:
            event.locality = draft.locality
        event.municipality = draft.municipality
        event.district = draft.district or event.district
        event.region = draft.region


def _apply_prices(event: Event, draft: EventDraft) -> None:
    """Update cached min/max prices when the incoming draft provides any."""
    low, high = price_span(draft)
    if low is not None:
        event.price_min_cents = low
    if high is not None:
        event.price_max_cents = high


def _merge_links(event: Event, draft: EventDraft) -> None:
    """Merge sanitized document and registration URLs."""
    event.official_url = _keep(event.official_url, safe_http_url(draft.official_url))
    event.registration_url = _keep(event.registration_url, safe_http_url(draft.registration_url))
    event.regulamento_url = _keep(event.regulamento_url, safe_http_url(draft.regulamento_url))
    event.guia_do_atleta_url = _keep(
        event.guia_do_atleta_url, safe_http_url(draft.guia_do_atleta_url)
    )
    event.news_url = _keep(event.news_url, safe_http_url(draft.news_url))
    event.results_url = _keep(event.results_url, safe_http_url(draft.results_url))
    if draft.results_published_at is not None and event.results_published_at is None:
        event.results_published_at = draft.results_published_at


def _update_coords_precision(event: Event, draft: EventDraft) -> None:
    """Take exact coordinates from the draft, else fill gaps from the gazetteer."""
    if event.coords_precision != "exact" and draft.latitude is not None:
        event.latitude, event.longitude = draft.latitude, draft.longitude
    had_coords = event.latitude is not None and event.longitude is not None
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, event.latitude, event.longitude, draft.municipality
    )
    draft_has_coords = draft.latitude is not None and draft.longitude is not None
    if event.coords_precision == "none" or draft_has_coords:
        event.coords_precision = coords_precision(
            draft_has_coords or had_coords,
            event.latitude,
            event.longitude,
        )


def _keep(current: str, incoming: str) -> str:
    """Keep."""
    return current or incoming


def _copy_timing(event: Event, draft: EventDraft) -> None:
    """Copy timing."""
    reg = safe_http_url(draft.registration_url)
    res = safe_http_url(draft.results_url)
    if reg:
        event.registration_url = reg
    if res:
        event.results_url = res
