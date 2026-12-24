"""Non-destructive merge of validated LLM extraction payloads into stored Events."""

from sqlalchemy.orm import Session

from sports_api.adapters_types import DistanceDraft, WindowDraft
from sports_api.circuits import settle_circuits
from sports_api.llm_schema import LlmDistanceOut, LlmExtractionOut
from sports_api.modalities import DEFAULT_TYPE
from sports_api.models import Event, RaceDistance
from sports_api.pipeline_children import add_unlisted
from sports_api.pipeline_windows import add_first_windows
from sports_api.textutil import normalize_name
from sports_api.tidy import is_same_name, village


def apply_llm_extraction(session: Session, event: Event, extracted: LlmExtractionOut) -> None:
    """Fill missing fields on ``event`` without overwriting deterministic values.

    Args:
        session: Open database session.
        event: Stored event row to enrich.
        extracted: Validated LLM extraction payload.
    """
    _fill_event_type(event, extracted)
    _fill_event_links(event, extracted)
    _fill_event_prose(event, extracted)
    _tidy_event(event, extracted)
    event.is_youth = event.is_youth or extracted.is_youth
    _fill_event_facts(event, extracted)
    _apply_distances(session, event, extracted.distances)


def _tidy_event(event: Event, extracted: LlmExtractionOut) -> None:
    """Store a tidier spelling of the name, the village, and the circuits by name."""
    if is_same_name(event.name, extracted.display_name):
        event.display_name = extracted.display_name
    place = village(extracted.locality, event.municipality)
    if not event.locality and place:
        event.locality = place
        words = [*event.search_text.split(), *normalize_name(place).split()]
        event.search_text = " ".join(dict.fromkeys(words))
    event.circuits = sorted({*event.circuits, *settle_circuits(extracted.circuits)})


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
    if not event.start_place and extracted.start_place:
        event.start_place = extracted.start_place
    _fill_event_rules(event, extracted)


def _fill_event_rules(event: Event, extracted: LlmExtractionOut) -> None:
    """Fill the empty pickup and refund rules of an event."""
    if not event.bib_pickup_info and extracted.bib_pickup_info:
        event.bib_pickup_info = extracted.bib_pickup_info
    if not event.refund_transfer_policy and extracted.refund_transfer_policy:
        event.refund_transfer_policy = extracted.refund_transfer_policy


def _fill_event_type(event: Event, extracted: LlmExtractionOut) -> None:
    """Replace the type only when it is the one given to a race of unknown type."""
    if event.event_type == DEFAULT_TYPE and extracted.event_type:
        event.event_type = extracted.event_type
        event.sub_discipline = extracted.sub_discipline or extracted.event_type


def _apply_distances(session: Session, event: Event, items: list[LlmDistanceOut]) -> None:
    """Fill the gaps of the stored distances, and add the others. Nothing is overwritten."""
    drafts = [_to_distance_draft(item) for item in items]
    for row, draft in add_unlisted(session, event, drafts):
        _fill_distance_gaps(row, draft)
        add_first_windows(session, event, row, draft)
    if event.price_min_cents is None:
        cents = [window.price_cents for item in items for window in item.windows]
        event.price_min_cents = min(cents, default=None)
        event.price_max_cents = max(cents, default=None)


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


def _fill_distance_gaps(row: RaceDistance, item: DistanceDraft) -> None:
    """Fill only None/empty fields on an existing distance row, and tidy its name."""
    if is_same_name(row.name, item.name):
        row.display_name = item.name
    _fill_distance_elevation(row, item)
    _fill_distance_points(row, item)
    _fill_distance_links(row, item)
    row.is_youth = row.is_youth or item.is_youth
    if row.min_age is None:
        row.min_age = item.min_age


def _fill_distance_elevation(row: RaceDistance, item: DistanceDraft) -> None:
    """Fill missing elevation and cutoff metrics on a distance."""
    if row.elevation_gain_m is None and item.elevation_gain_m is not None:
        row.elevation_gain_m = item.elevation_gain_m
    if row.elevation_loss_m is None and item.elevation_loss_m is not None:
        row.elevation_loss_m = item.elevation_loss_m
    if row.cutoff_minutes is None and item.cutoff_minutes is not None:
        row.cutoff_minutes = item.cutoff_minutes


def _fill_distance_points(row: RaceDistance, item: DistanceDraft) -> None:
    """Fill missing aid-station and ITRA point fields."""
    if row.aid_stations_count is None and item.aid_stations_count is not None:
        row.aid_stations_count = item.aid_stations_count
    if row.itra_points is None and item.itra_points is not None:
        row.itra_points = item.itra_points


def _fill_distance_links(row: RaceDistance, item: DistanceDraft) -> None:
    """Fill missing UTMB category and GPX URL fields."""
    if not row.utmb_index_category and item.utmb_index_category:
        row.utmb_index_category = item.utmb_index_category
    if not row.gpx_url and item.gpx_url:
        row.gpx_url = item.gpx_url
