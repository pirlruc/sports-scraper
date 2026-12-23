"""Synthetic calendar rows for the local UI. Names are fictional."""

from datetime import UTC, date, datetime, timedelta
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import session_scope
from sports_api.editions import edition_and_key
from sports_api.elevation import DEMO_GPX_URL
from sports_api.models import EnrollmentWindow, Event, EventChange, RaceDistance
from sports_api.textutil import distance_bucket, normalize_name, slug_for


class _Row(NamedTuple):
    """One fictional race. Coordinates are omitted when latitude is None."""

    name: str
    year: int
    month: int
    day: int
    municipality: str
    district: str
    region: str
    event_type: str
    km: float
    latitude: float | None
    longitude: float | None
    gpx: str


_GPX = DEMO_GPX_URL
_LINES = (
    "Trail da Serra Ficticia|2026|6|14|Sintra|Lisboa|mainland|trail|18|38.8|-9.4|gpx",
    "Estrada do Tejo Ficticia|2026|3|8|Lisboa|Lisboa|mainland|road|10|38.7|-9.1|",
    "Caminhada do Douro Ficticia|2026|4|12|Porto|Porto|mainland|walk|8|41.1|-8.6|",
    "Corta-Mato de Coimbra Ficticia|2026|2|2|Coimbra|Coimbra|mainland|cross_country|6|40.2|-8.4|",
    "Pista de Braga Ficticia|2026|5|3|Braga|Braga|mainland|track|5|41.5|-8.4|",
    "Obstaculos do Minho Ficticia|2026|9|19|Viana|Viana|mainland|ocr|12|41.7|-8.8|",
    "Trail da Madeira Ficticia|2027|7|4|Funchal|Madeira|madeira|trail|22|32.6|-16.9|",
    "Estrada do Funchal Ficticia|2027|1|18|Funchal|Madeira|madeira|road|21|32.6|-16.9|",
    "Caminhada dos Acores Ficticia|2027|8|9|P Delgada|Sao Miguel|azores|walk|10|37.7|-25.7|",
    "Corta-Mato da Horta Ficticia|2026|11|1|Horta|Faial|azores|cross_country|8|38.5|-28.6|",
    "Pista de Angra Ficticia|2027|10|11|Angra|Terceira|azores|track|10|||",
    "Obstaculos de Lagos Ficticia|2026|12|6|Lagos|Faro|mainland|ocr|15|37.1|-8.7|",
)


def _catalog() -> tuple[_Row, ...]:
    """Catalog."""
    return tuple(_parse(line) for line in _LINES)


def _parse(line: str) -> _Row:
    """Parse."""
    parts = line.split("|")
    name, year, month, day = parts[0], parts[1], parts[2], parts[3]
    municipality, district, region, event_type = parts[4], parts[5], parts[6], parts[7]
    km, lat, lon, gpx = parts[8], parts[9], parts[10], parts[11]
    return _Row(
        name,
        int(year),
        int(month),
        int(day),
        municipality,
        district,
        region,
        event_type,
        float(km),
        float(lat) if lat else None,
        float(lon) if lon else None,
        _GPX if gpx else "",
    )


def _refresh_demo_window(session: Session, event: Event, now: datetime) -> None:
    """Keep the demo registration inside the current week."""
    window = session.scalars(
        select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
    ).first()
    if window is None:
        return
    window.opens_at = now - timedelta(days=2)
    window.closes_at = now + timedelta(days=3)


def seed_if_requested(settings: Settings) -> None:
    """Insert the fictional catalog when SEED_DEMO is set, and keep windows current.

    Args:
        settings: Process settings.
    """
    if not settings.seed_demo:
        return
    with session_scope(settings) as session:
        now = datetime.now(UTC)
        for row in _catalog():
            _ensure(session, row, now)
        session.commit()


def _ensure(session: Session, row: _Row, now: datetime) -> None:
    """Insert a missing demo, or refresh the window of one that already exists."""
    slug = slug_for(row.name, row.year, row.municipality)
    existing = session.scalars(select(Event).where(Event.slug == slug)).first()
    if existing is not None:
        _refresh_demo_window(session, existing, now)
        return
    event = _event(row)
    session.add(event)
    session.flush()
    distance = _distance(event, row)
    session.add(distance)
    session.flush()
    session.add(_window(event, distance, now))
    if row.gpx:
        # One change of the feed, so the commit triggers of the feed run on the demo data too.
        session.add(
            EventChange(
                event_id=event.id, change_type="gpx_added", old_value="", new_value=DEMO_GPX_URL
            )
        )


def _event(row: _Row) -> Event:
    """Event."""
    when = date(row.year, row.month, row.day)
    edition, key = edition_and_key(row.name)
    gear = "Manta e apito." if row.event_type == "trail" else ""
    return Event(
        name=row.name,
        slug=slug_for(row.name, row.year, row.municipality),
        normalized_name=normalize_name(row.name),
        search_text=normalize_name(f"{row.name} {row.municipality}"),
        event_type=row.event_type,
        sub_discipline=row.event_type,
        region=row.region,
        district=row.district,
        municipality=row.municipality,
        latitude=row.latitude,
        longitude=row.longitude,
        coords_precision=(
            "exact" if row.latitude is not None and row.longitude is not None else "none"
        ),
        start_date=when,
        end_date=when,
        edition_year=row.year,
        edition_number=edition,
        series_key=key,
        official_url=f"https://example.invalid/{row.year}",
        regulamento_url=f"https://example.invalid/{row.year}/regulamento",
        results_url="https://example.invalid/serra/results" if row.gpx else "",
        status="upcoming",
        circuits_and_certifications=["ATRP"] if row.event_type == "trail" else [],
        mandatory_gear_summary=gear,
        price_min_cents=1500,
        price_max_cents=3200,
    )


def _distance(event: Event, row: _Row) -> RaceDistance:
    """Distance."""
    gain = 700 if row.gpx else 40
    return RaceDistance(
        event_id=event.id,
        name="Curto" if row.gpx else "Prova",
        normalized_name=normalize_name("Curto" if row.gpx else "Prova"),
        sub_discipline=row.event_type,
        distance_km=row.km,
        distance_bucket=distance_bucket(row.event_type, row.km),
        elevation_gain_m=gain,
        elevation_loss_m=gain,
        gpx_url=row.gpx,
        spots_remaining=40,
    )


def _window(event: Event, distance: RaceDistance, now: datetime) -> EnrollmentWindow:
    """Window."""
    return EnrollmentWindow(
        event_id=event.id,
        race_distance_id=distance.id,
        phase_name="Regular",
        opens_at=now - timedelta(days=2),
        closes_at=now + timedelta(days=3),
        price_cents=2500,
    )
