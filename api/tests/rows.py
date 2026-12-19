"""Stored rows for tests that query, not ingest."""

from datetime import date

from sports_api.models import Event, RaceDistance
from sports_api.textutil import normalize_name, slug_for


def make_event(
    name: str, day: date = date(2026, 8, 1), *, kind: str = "road", district: str = "Lisboa"
) -> Event:
    """Build an upcoming event. Set other columns on the result.

    Args:
        name: Event name.
        day: Race day.
        kind: Modality, also used as the sub-discipline.
        district: District, also used as the municipality unless it is Lisboa.

    Returns:
        An event that is not in a session yet.
    """
    place = "Sintra" if district == "Lisboa" else district
    folded = normalize_name(name)
    return Event(
        name=name,
        slug=slug_for(name, day.year, place),
        normalized_name=folded,
        search_text=folded,
        event_type=kind,
        sub_discipline=kind,
        region="mainland",
        district=district,
        municipality=place,
        start_date=day,
        edition_year=day.year,
        status="upcoming",
    )


def make_distance(event: Event, distance: int, bucket: str) -> RaceDistance:
    """Return a distance of a saved race, named after its length."""
    name = f"{distance} km"
    return RaceDistance(
        event_id=event.id,
        name=name,
        normalized_name=name,
        distance_km=distance,
        distance_bucket=bucket,
    )
