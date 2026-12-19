"""A whole run of search discovery against fake sites."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.pipeline import upsert_event
from tests.discoverykit import CLUB, RACE, TRAIL, Web, club_race, discover
from tests.test_pipeline import _draft


def test_a_race_two_steps_from_a_calendar_is_found_once(session: Session) -> None:
    """The club page leads to the race. The next run reads only that race again."""
    club_race(session, f"{CLUB}inscrever")
    links = '<a href="/provas/trail-de-faro-2027">Trail</a><a href="/trail-2019">Trail 2019</a>'
    web = Web({CLUB: f"<h1>Clube</h1>{links}", RACE: TRAIL})
    run = discover(session, web)
    found = session.query(Event).filter_by(municipality="Faro").one()
    assert (found.start_date, len(found.distances)) == (date(2027, 3, 14), 1)
    assert (run.status, run.events_new, run.rejected) == ("success", 1, {"not_race": 1})
    assert run.raw_cards_found == run.events_seen + sum(run.rejected.values())
    assert f"{CLUB}trail-2019" not in web.calls
    web.calls.clear()
    again = discover(session, web)
    assert [url for url in web.calls if url.startswith(CLUB)] == [RACE, f"{CLUB}r/regulamento"]
    assert (again.events_seen, again.events_new) == (1, 0)
    assert again.rejected == {"examined": 1}


def test_a_calendar_race_is_never_changed_by_an_unknown_page(session: Session) -> None:
    """A matching page that says the race is off is only counted."""
    event = club_race(session, f"{CLUB}inscrever")
    body = TRAIL.replace("Trail de Faro", "Corrida de Olhão").replace(
        "14 de março", "7 de fevereiro"
    )
    run = discover(session, Web({CLUB: f"{body}<p>A prova foi cancelada</p>"}))
    assert (event.status, event.source_count) == ("upcoming", 1)
    assert run.rejected == {"duplicate": 1}


def test_rejected_addresses_are_written_nowhere(session: Session) -> None:
    """Refused, missing, and moved pages leave a digest and a count."""
    for number, path in enumerate(("refused", "missing", "moved-trail")):
        draft = _draft("trilhoperdido")
        draft.external_id, draft.name = path, f"Prova {number}"
        draft.start_date = date(2027, 2 + number, 1)
        draft.registration_url = f"https://{path}.example.pt/x"
        upsert_event(session, draft)
    session.commit()
    web = Web({}, refused="https://refused.example.pt/")
    run = discover(session, web)
    assert run.status == "failed"
    assert run.rejected == {"refused": 1, "fetch_failed": 2}
    stored = session.execute(
        text(
            "SELECT url FROM http_cache UNION ALL SELECT message FROM scrape_run_errors "
            "UNION ALL SELECT error_summary FROM scrape_runs UNION ALL SELECT error FROM sync_jobs"
        )
    ).scalars()
    assert not [value for value in stored if "example.pt" in value]


def test_a_redirect_is_checked_again(session: Session) -> None:
    """A club page that leads to a listed calendar is not read as a new race."""
    club_race(session, CLUB + "x")
    home = '<h1>Clube</h1><a href="/moved-trail">Trail de Faro</a>'
    web = Web(
        {CLUB: home, f"{CLUB}moved-trail": TRAIL}, moved="https://www.trilhoperdido.com/evento/Y"
    )
    assert discover(session, web).rejected == {"not_race": 1, "own_adapter": 1}


def test_the_cap_counts_new_pages_only(session: Session) -> None:
    """With a cap of one, the club page is read and its links wait."""
    club_race(session, f"{CLUB}inscrever")
    home = '<h1>Clube</h1><a href="/provas/trail-de-faro-2027">Trail</a>'
    run = discover(session, Web({CLUB: home, RACE: TRAIL}), limit=1)
    assert (run.pages_fetched, run.events_new) == (1, 0)
