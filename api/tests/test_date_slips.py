"""Dates that a source wrote wrong."""

from datetime import date

from test_pipeline import _draft

from sports_api.adapters_ical import ical_events
from sports_api.pipeline import settle_draft


def test_an_end_before_the_start_is_dropped() -> None:
    """A calendar wrote ``27/03 a 28/02``, and the race then ended before it began."""
    draft = _draft("aaporto")
    draft.start_date, draft.end_date = date(2027, 3, 27), date(2027, 2, 28)
    settle_draft(draft)
    assert draft.end_date is None


def test_a_day_that_does_not_exist_costs_one_race_of_a_calendar() -> None:
    """The other races of the document are still read."""
    race = "BEGIN:VEVENT\nSUMMARY:{}\nDTSTART:{}\nEND:VEVENT\n"
    body = (
        "BEGIN:VCALENDAR\n" + race.format("Errada", "20270231") + race.format("Certa", "20270301")
    )
    found = ical_events(body.encode(), "atrp", "https://example.test/feed.ics")
    assert [draft.name for draft in found] == ["Certa"]
