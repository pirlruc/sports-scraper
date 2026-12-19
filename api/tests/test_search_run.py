"""A discovery run that uses a search API, and the texts it asks for."""

from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.models_search import SearchExamined
from sports_api.search_provider import SearchStoppedError
from sports_api.search_queries import next_queries, query_texts
from tests.discoverykit import RACE, TRAIL, Engine, Web, club_race, discover


@pytest.mark.parametrize("may_remember", [True, False])
def test_a_searched_race_is_stored_and_the_rest_leaves_no_address(
    session: Session, may_remember: bool
) -> None:
    """Terms that forbid any trace of the results also forbid the digest."""
    club_race(session, "")
    engine = Engine(
        ["https://www.facebook.com/x", RACE, "https://blog.example.pt/"],
        SearchStoppedError("fake answered HTTP 432"),
        may_remember=may_remember,
    )
    web = Web({RACE: TRAIL, "https://blog.example.pt/": "<h1>Receitas</h1>"})
    run = discover(session, web, search=engine)
    assert (run.events_new, run.queries_used, run.status) == (1, 2, "warning")
    assert run.error_summary == "search stopped: fake answered HTTP 432"
    assert run.rejected == {"not_organizer": 1, "not_race": 1}
    assert session.query(SearchExamined).count() == int(may_remember)
    stored = session.execute(text("SELECT query_text FROM search_queries")).scalars().all()
    assert not [item for item in stored if "example.pt" in item or "facebook" in item]


def test_query_texts_cover_months_regions_and_modalities() -> None:
    """Twenty regions, four months, and three modalities, across the year end."""
    texts = query_texts(date(2026, 12, 19))
    assert len(texts) == len(set(texts)) == 240
    assert "corrida Évora março 2027 inscrições" in texts
    assert not [item for item in texts if "2026" in item or "maio" in item]
    asked = {texts[0]: date(2026, 12, 1), texts[1]: date(2026, 12, 8)}
    assert next_queries(texts, asked, 240)[-2:] == [texts[0], texts[1]]
