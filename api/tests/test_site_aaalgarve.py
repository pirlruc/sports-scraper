"""Pages of the Algarve association."""

from datetime import date

from sports_api.adapters import AlgarveAdapter
from sports_api.places import settle_place
from tests.pages import saved


def test_algarve_list_skips_postponed_and_cycling() -> None:
    """A postponed race still shows its old date."""
    adapter = AlgarveAdapter()
    page = saved("aaalgarve_list.html", "https://www.crono.aaalgarve.org/eventos")
    (draft,) = adapter.discover(page)
    assert adapter.count_cards(page) == 3
    settle_place(draft)
    assert (draft.municipality, draft.start_date) == ("Faro", date(2026, 12, 20))


def test_algarve_event_keeps_only_links_of_the_event() -> None:
    """The site menu and the entrants are not event links."""
    url = "https://www.crono.aaalgarve.org/eventos/corrida-ficticia"
    draft = AlgarveAdapter().detail(saved("aaalgarve_event.html", url))
    assert draft is not None
    assert (draft.registration_url, draft.regulamento_url) == (
        "",
        "https://www.crono.aaalgarve.org/uploads/regulamento.pdf",
    )
    (race,) = draft.distances
    assert (race.name, race.distance_km) == ("Corrida Principal", 10)
    assert race.start_datetime is not None and race.start_datetime.hour == 10
    assert AlgarveAdapter().detail(saved("aaporto.html", url)) is None
