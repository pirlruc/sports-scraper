"""One stored race that an operator corrects."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, EventDraft, WindowDraft
from sports_api.edits import edit_event
from sports_api.models import Event
from sports_api.pipeline import upsert_event
from sports_api.schema_edit import EventEdit
from sports_api.schema_edit_out import EventEditOut

DAY = date(2027, 5, 9)
CLOSES = datetime(2027, 5, 1, 22, 0, tzinfo=UTC)


def draft(name: str = "Corrida Ficticia", day: date = DAY, *, price: int = 1000) -> EventDraft:
    """Return what the source says at every crawl."""
    phase = WindowDraft("Fase 1", CLOSES - timedelta(days=60), CLOSES, price)
    run = DistanceDraft(name="10 km", distance_km=10, sub_discipline="road", windows=[phase])
    return EventDraft(
        source_id="fpatletismo",
        source_url="https://example.invalid/1",
        external_id="1",
        name=name,
        start_date=day,
        event_type="road",
        sub_discipline="road",
        region="mainland",
        municipality="Sintra",
        district="Lisboa",
        distances=[run],
        distances_complete=True,
    )


def crawled(session: Session, item: EventDraft | None = None) -> Event:
    """Store what the source says, as a crawl does."""
    event = upsert_event(session, item or draft())
    session.commit()
    return event


def edited(session: Session, event: Event, body: dict[str, object]) -> EventEditOut:
    """Correct an event."""
    return edit_event(session, str(event.id), EventEdit.model_validate(body))
