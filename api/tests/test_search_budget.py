"""The query budget, its rotation, and the search turns of a run."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.db import make_engine, make_session_factory
from sports_api.models_search import SearchQuery
from sports_api.pipeline import open_run
from sports_api.search_lane import SearchLane
from sports_api.search_ledger import last_answered, reserve
from sports_api.search_provider import SearchFailedError, SearchStoppedError
from sports_api.settings import Settings
from tests.discoverykit import Engine


def _lane(
    session: Session, engine: Engine | None, waits: list[float], limit: int = 3
) -> SearchLane:
    """Build a lane that records its waits."""
    run = open_run(session, "search_discovery")
    return SearchLane(session, engine, run, limit, set(), waits.append)


def test_the_attempt_is_stored_before_it_is_sent(session: Session, settings: Settings) -> None:
    """A crash after sending costs one query. It can never spend more than the budget."""
    other = make_session_factory(make_engine(settings))()

    class Witness(Engine):
        """Looks at the ledger from outside while the query is on its way."""

        def search(self, query: str) -> list[str]:
            """Find the row of this query."""
            row = other.query(SearchQuery).filter_by(query_text=query).one()
            assert row.results_count is None
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _lane(session, Witness(), []).next_url()
    other.close()
    session.rollback()
    today = datetime.now(UTC).date()
    assert reserve(session, today, 1, "fake", "again") is None
    assert reserve(session, date(2020, 1, 1), 1, "fake", "another day") is not None
    assert last_answered(session) == {}


def test_queries_are_sent_one_by_one_and_only_when_needed(session: Session) -> None:
    """The second query waits until the addresses of the first are used."""
    waits: list[float] = []
    engine = Engine(["https://a.pt/1", "https://a.pt/2"], [], ["https://a.pt/3"])
    lane = _lane(session, engine, waits)
    assert (lane.next_url(), lane.next_url(), len(engine.asked)) == (
        "https://a.pt/1",
        "https://a.pt/2",
        1,
    )
    assert (lane.next_url(), lane.next_url(), lane.stopped) == ("https://a.pt/3", "", "")
    assert waits == [1.1, 1.1]
    counts = [(row.results_count, row.fresh_count) for row in session.query(SearchQuery)]
    assert sorted(counts) == [(0, 0), (1, 1), (2, 2)]
    again = _lane(session, engine, waits)
    assert (again.next_url(), len(engine.asked)) == ("", 3)
    assert _lane(session, None, waits).next_url() == ""


def test_two_failures_or_one_refusal_end_the_search(session: Session) -> None:
    """A failed query has no answer, so it stays first in line."""
    waits: list[float] = []
    failing = Engine(SearchFailedError("slow", 90), SearchFailedError("slow"))
    lane = _lane(session, failing, waits, limit=10)
    assert (lane.next_url(), lane.stopped, waits) == ("", "slow", [30.0])
    refused = Engine(SearchStoppedError("fake answered HTTP 401"))
    lane = _lane(session, refused, waits, limit=10)
    assert (lane.next_url(), len(refused.asked)) == ("", 1)
    assert refused.asked == failing.asked[:1]
