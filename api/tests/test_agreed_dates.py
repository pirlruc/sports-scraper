"""Sources that disagree about a date do not move the race back and forth."""

from datetime import date

from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.adapters_html import node_lines
from sports_api.adapters_types import HTMLParser
from sports_api.models import Event, EventChange
from sports_api.pipeline import upsert_event
from tests.test_pipeline import _draft

FIRST, SECOND, LATER = date(2026, 6, 14), date(2026, 6, 15), date(2026, 9, 6)


def _says(source: str, day: date) -> EventDraft:
    """Return what one source publishes about the race."""
    draft = _draft(source)
    draft.start_date, draft.end_date = day, day
    return draft


def _sync(session: Session, *drafts: EventDraft) -> Event:
    """Store the pages of one crawl and return the race they share."""
    events = {upsert_event(session, draft).id for draft in drafts}
    session.commit()
    (event_id,) = events
    return session.get_one(Event, event_id)


def test_a_disagreement_is_not_a_change(session: Session) -> None:
    """The first date stays, however often both pages are read."""
    for _ in range(3):
        event = _sync(session, _says("atrp", FIRST), _says("lap2go", SECOND))
    assert event.start_date == FIRST
    assert session.query(EventChange).count() == 0


def test_a_source_that_changes_its_date_moves_the_race(session: Session) -> None:
    """The other source may be slow to follow."""
    _sync(session, _says("atrp", FIRST), _says("lap2go", FIRST))
    for _ in range(2):
        event = _sync(session, _says("lap2go", LATER), _says("atrp", FIRST))
    assert (event.start_date, event.end_date) == (LATER, LATER)
    event = _sync(session, _says("atrp", LATER), _says("lap2go", LATER))
    assert event.start_date == LATER
    assert [row.change_type for row in session.query(EventChange).all()] == ["date_changed"]


def test_the_only_source_always_decides(session: Session) -> None:
    """Also for a link that was stored before dates were remembered."""
    event = _sync(session, _says("atrp", FIRST))
    event.sources[0].announced_start = None
    session.commit()
    assert _sync(session, _says("atrp", LATER)).start_date == LATER


def test_scripts_are_not_page_text() -> None:
    """A translation table in a script once cancelled a race."""
    page = "<body><h1>Maratona</h1><script>{'x':'corrida cancelada'}</script>"
    page += "<style>p{color:red}</style><template>prova cancelada</template><p>7 de novembro</p>"
    assert node_lines(HTMLParser(page).body) == ["Maratona", "7 de novembro"]
