"""Non-destructive merge of validated LLM extraction payloads into stored Events."""

from sqlalchemy.orm import Session

from sports_api.adapters_types import DistanceDraft, WindowDraft
from sports_api.llm_schema import LlmDistanceOut, LlmExtractionOut
from sports_api.models import Event, RaceDistance
from sports_api.pipeline_children import replace_children
from sports_api.textutil import normalize_name


def apply_llm_extraction(session: Session, event: Event, extracted: LlmExtractionOut) -> None:
    """Fill missing fields on ``event`` without overwriting deterministic values.

    Args:
        session: Open database session.
        event: Stored event row to enrich.
        extracted: Validated LLM extraction payload.
    """
    _fill_event_links(event, extracted)
    _fill_event_prose(event, extracted)
    event.is_youth = event.is_youth or extracted.is_youth
    _fill_event_facts(event, extracted)
    _apply_distances(session, event, extracted.distances)


def _fill_event_links(event: Event, extracted: LlmExtractionOut) -> None:
    """Fill empty document URLs on an event."""
    if not event.regulamento_url and extracted.regulamento_url:
        event.regulamento_url = extracted.regulamento_url
    if not event.guia_do_atleta_url and extracted.guia_do_atleta_url:
        event.guia_do_atleta_url = extracted.guia_do_atleta_url


def _fill_event_facts(event: Event, extracted: LlmExtractionOut) -> None:
    """Fill the timing facts that the name and the text rules left open."""
    event.edition_number = event.edition_number or extracted.edition_number
    event.timing_provider = event.timing_provider or extracted.timing_provider
    if event.has_chip_timing is None:
        event.has_chip_timing = extracted.has_chip_timing
    if event.has_pacers is None:
        event.has_pacers = extracted.has_pacers


def _fill_event_prose(event: Event, extracted: LlmExtractionOut) -> None:
    """Fill empty logistics prose fields on an event."""
    if not event.mandatory_gear_summary and extracted.mandatory_gear_summary:
        event.mandatory_gear_summary = extracted.mandatory_gear_summary
    if not event.bib_pickup_info and extracted.bib_pickup_info:
        event.bib_pickup_info = extracted.bib_pickup_info
    if not event.refund_transfer_policy and extracted.refund_transfer_policy:
        event.refund_transfer_policy = extracted.refund_transfer_policy


def _apply_distances(session: Session, event: Event, items: list[LlmDistanceOut]) -> None:
    """Populate distances if absent, or fill missing metrics on existing rows."""
    if not items:
        return
    existing = list(event.distances)
    if not existing:
        drafts = [_to_distance_draft(item) for item in items]
        replace_children(session, event, drafts)
        return
    for item in items:
        match = _find_matching_distance(existing, item)
        if match is not None:
            _fill_distance_gaps(match, item)


def _to_distance_draft(item: LlmDistanceOut) -> DistanceDraft:
    """Convert a validated LLM distance to a DistanceDraft."""
    return DistanceDraft(
        name=item.name,
        distance_km=item.distance_km,
        sub_discipline=item.sub_discipline,
        elevation_gain_m=item.elevation_gain_m,
        elevation_loss_m=item.elevation_loss_m,
        cutoff_minutes=item.cutoff_minutes,
        aid_stations_count=item.aid_stations_count,
        itra_points=item.itra_points,
        is_youth=item.is_youth,
        min_age=item.min_age,
        utmb_index_category=item.utmb_index_category,
        gpx_url=item.gpx_url,
        windows=[
            WindowDraft(
                phase_name=w.phase_name,
                opens_at=w.opens_at,
                closes_at=w.closes_at,
                price_cents=w.price_cents,
                federated_price_cents=w.federated_price_cents,
                insurance_cents=w.insurance_cents,
            )
            for w in item.windows
        ],
    )


def _find_matching_distance(
    existing: list[RaceDistance], item: LlmDistanceOut
) -> RaceDistance | None:
    """Match an existing distance by normalized name or km tolerance."""
    norm = normalize_name(item.name)
    for row in existing:
        if not row.is_active:
            continue
        if row.normalized_name == norm or abs(float(row.distance_km) - item.distance_km) <= 0.5:
            return row
    return None


def _fill_distance_gaps(row: RaceDistance, item: LlmDistanceOut) -> None:
    """Fill only None/empty fields on an existing distance row."""
    _fill_distance_elevation(row, item)
    _fill_distance_points(row, item)
    _fill_distance_links(row, item)
    row.is_youth = row.is_youth or item.is_youth
    if row.min_age is None:
        row.min_age = item.min_age


def _fill_distance_elevation(row: RaceDistance, item: LlmDistanceOut) -> None:
    """Fill missing elevation and cutoff metrics on a distance."""
    if row.elevation_gain_m is None and item.elevation_gain_m is not None:
        row.elevation_gain_m = item.elevation_gain_m
    if row.elevation_loss_m is None and item.elevation_loss_m is not None:
        row.elevation_loss_m = item.elevation_loss_m
    if row.cutoff_minutes is None and item.cutoff_minutes is not None:
        row.cutoff_minutes = item.cutoff_minutes


def _fill_distance_points(row: RaceDistance, item: LlmDistanceOut) -> None:
    """Fill missing aid-station and ITRA point fields."""
    if row.aid_stations_count is None and item.aid_stations_count is not None:
        row.aid_stations_count = item.aid_stations_count
    if row.itra_points is None and item.itra_points is not None:
        row.itra_points = item.itra_points


def _fill_distance_links(row: RaceDistance, item: LlmDistanceOut) -> None:
    """Fill missing UTMB category and GPX URL fields."""
    if not row.utmb_index_category and item.utmb_index_category:
        row.utmb_index_category = item.utmb_index_category
    if not row.gpx_url and item.gpx_url:
        row.gpx_url = item.gpx_url
