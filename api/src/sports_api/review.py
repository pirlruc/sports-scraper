"""Races that an operator should look at: facts that are missing, or that a model filled."""

from datetime import date

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session

from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.schema_edit_out import ReviewItemOut, ReviewPageOut

_READERS = ("", "rules")


def review_list(session: Session, today: date, limit: int) -> ReviewPageOut:
    """List the upcoming races without distances or prices, or with facts of a model.

    Args:
        session: Open database session.
        today: Races before this day are left out.
        limit: Most rows to return. The soonest come first.

    Returns:
        The rows, and how many there are in all.
    """
    distances = exists().where(RaceDistance.event_id == Event.id, RaceDistance.is_active)
    prices = exists().where(EnrollmentWindow.event_id == Event.id)
    by_model = Event.extracted_by_model.not_in(_READERS)
    wanted = (
        Event.start_date >= today,
        Event.status != "cancelled",
        or_(~distances, ~prices, by_model),
    )
    total = session.scalar(select(func.count()).select_from(Event).where(*wanted)) or 0
    stmt = (
        select(Event, distances, prices)
        .where(*wanted)
        .order_by(Event.start_date, Event.name)
        .limit(limit)
    )
    items = [
        _item(event, has_distances, has_prices)
        for event, has_distances, has_prices in session.execute(stmt)
    ]
    return ReviewPageOut(items=items, total=total)


def _item(event: Event, has_distances: bool, has_prices: bool) -> ReviewItemOut:
    """Describe one race and what it lacks."""
    lacks = {
        "distances": not has_distances,
        "prices": not has_prices,
        "start_place": not event.start_place,
        "regulation": not event.regulamento_url,
    }
    model = event.extracted_by_model or ""
    return ReviewItemOut(
        id=event.id,
        slug=event.slug,
        name=event.title,
        start_date=event.start_date,
        municipality=event.municipality,
        missing=[name for name, lacking in lacks.items() if lacking],
        model="" if model in _READERS else model,
    )
