"""An operator corrects the facts of an event."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import EventChange
from tests.editkit import crawled, draft, edited


def test_an_edit_survives_the_next_crawl(session: Session) -> None:
    """The source keeps its wrong name, type, and town, and the edit stays."""
    event = crawled(session)
    facts: dict[str, object] = {
        "name": "Corrida da Praia",
        "event_type": "trail",
        "municipality": "lagos",
        "official_url": "https://praia.example/",
    }
    out = edited(session, event, {"facts": facts})
    assert out.locked_fields == ["event_type", "name", "official_url", "place"]
    crawled(session)
    session.refresh(event)
    assert (event.name, event.normalized_name) == ("Corrida da Praia", "corrida da praia")
    assert (event.event_type, event.sub_discipline) == ("trail", "trail")
    assert (event.municipality, event.district) == ("Lagos", "Faro")
    assert event.coords_precision == "municipality"
    assert event.official_url == "https://praia.example/"
    assert {"praia", "lagos"} <= set(event.search_text.split())


def test_a_crawl_after_an_edit_is_no_news(session: Session) -> None:
    """The refused values of a source do not move ``updated_at`` or the change feed."""
    event = crawled(session)
    facts: dict[str, object] = {"name": "Outra", "start_date": "2027-06-01", "status": "cancelled"}
    edited(session, event, {"facts": facts})
    session.refresh(event)
    moment = event.updated_at
    kinds = session.scalars(select(EventChange.change_type)).all()
    assert sorted(kinds) == ["date_changed", "status_changed"]
    crawled(session)
    session.refresh(event)
    assert event.updated_at == moment
    assert (event.start_date, event.status) == (date(2027, 6, 1), "cancelled")
    assert len(session.scalars(select(EventChange.id)).all()) == 2


def test_an_unlocked_field_follows_the_source_again(session: Session) -> None:
    """Unlocking keeps the value until the next crawl."""
    event = crawled(session)
    edited(session, event, {"facts": {"name": "Outra"}})
    out = edited(session, event, {"unlock": ["name"]})
    assert (out.facts.name, out.locked_fields) == ("Outra", [])
    crawled(session)
    session.refresh(event)
    assert event.name == "Corrida Ficticia"


def test_a_cleared_value_stays_empty(session: Session) -> None:
    """An empty text and a null are corrections too."""
    item = draft()
    item.organizer_name = "Clube"
    event = crawled(session, item)
    facts: dict[str, object] = {
        "organizer_name": "",
        "has_pacers": None,
        "municipality": "Atlantis",
    }
    out = edited(session, event, {"facts": facts})
    crawled(session, item)
    session.refresh(event)
    assert (event.organizer_name, event.municipality, event.latitude) == ("", "Atlantis", None)
    assert out.facts.has_pacers is None
