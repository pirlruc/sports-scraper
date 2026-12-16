"""Synthetic calendar rows for the local UI. Names are fictional."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.db import session_scope
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.settings import Settings
from sports_api.textutil import distance_bucket, normalize_name, slug_for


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
    """Insert the demo race when SEED_DEMO is set, and keep its window current.

    Args:
        settings: Process settings.
    """
    if not settings.seed_demo:
        return
    with session_scope(settings) as session:
        slug = slug_for("Trail da Serra Ficticia", 2026, "Sintra")
        now = datetime.now(UTC)
        existing = session.scalars(select(Event).where(Event.slug == slug)).first()
        if existing is not None:
            _refresh_demo_window(session, existing, now)
            session.commit()
            return
        event = Event(
            name="Trail da Serra Ficticia",
            slug=slug,
            normalized_name=normalize_name("Trail da Serra Ficticia"),
            search_text=normalize_name("Trail da Serra Ficticia Sintra"),
            event_type="trail",
            sub_discipline="trail",
            region="mainland",
            district="Lisboa",
            municipality="Sintra",
            latitude=38.8,
            longitude=-9.4,
            start_date=datetime.now(UTC).date().replace(month=6, day=14),
            end_date=datetime.now(UTC).date().replace(month=6, day=14),
            edition_year=2026,
            official_url="https://example.invalid/serra",
            regulamento_url="https://example.invalid/serra/regulamento",
            results_url="https://example.invalid/serra/results",
            status="upcoming",
            circuits_and_certifications=["ATRP"],
            mandatory_gear_summary="Manta e apito.",
        )
        session.add(event)
        session.flush()
        distance = RaceDistance(
            event_id=event.id,
            name="Curto",
            normalized_name=normalize_name("Curto"),
            sub_discipline="trail",
            distance_km=18,
            distance_bucket=distance_bucket("trail", 18),
            elevation_gain_m=700,
            elevation_loss_m=700,
            gpx_url="https://example.invalid/serra.gpx",
            itra_points=1,
            spots_remaining=40,
        )
        session.add(distance)
        session.flush()
        session.add(
            EnrollmentWindow(
                event_id=event.id,
                race_distance_id=distance.id,
                phase_name="Regular",
                opens_at=now - timedelta(days=2),
                closes_at=now + timedelta(days=3),
                price_cents=2500,
            ),
        )
        session.commit()
