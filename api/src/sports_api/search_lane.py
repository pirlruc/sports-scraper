"""The search lane of a discovery run: one query at a time, only when pages run out."""

import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from sports_api.discovery_urls import url_digest
from sports_api.models import ScrapeRun
from sports_api.models_search import SearchQuery
from sports_api.schedule import LISBON
from sports_api.search_ledger import last_answered, reserve, settle
from sports_api.search_provider import SearchFailedError, SearchProvider, SearchStoppedError
from sports_api.search_queries import next_queries, query_texts

# Brave allows one query a second on its smallest plan.
_PAUSE_SECONDS = 1.1
_LONGEST_WAIT = 30.0
_MOST_FAILURES = 2


class SearchLane:
    """Addresses from a search API, held in memory and never stored."""

    def __init__(
        self,
        session: Session,
        provider: SearchProvider | None,
        run: ScrapeRun,
        limit: int,
        skip: set[str],
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Prepare the queries that are due.

        Args:
            session: Open database session.
            provider: Search API, or None without a key.
            run: The run that counts the queries.
            limit: Most queries of one UTC day.
            skip: Digests of pages that need no reading.
            sleep: Waits between queries.
        """
        self._session = session
        self._provider = provider
        self._run = run
        self._limit = limit
        self._skip = skip
        self._sleep = sleep
        self._urls: deque[str] = deque()
        self._failures = 0
        self.stopped = ""
        self._texts: deque[str] = deque()
        if provider is not None:
            texts = query_texts(datetime.now(LISBON).date())
            self._texts.extend(next_queries(texts, last_answered(session), limit))

    def next_url(self) -> str:
        """Return the next new address, asking the search API when none is left.

        Returns:
            An address, or an empty string when the lane has ended.
        """
        while not self._urls and self._texts and not self.stopped:
            self._ask(self._texts.popleft())
        return self._urls.popleft() if self._urls else ""

    def _ask(self, text: str) -> None:
        """Spend one query. The attempt is stored before it is sent."""
        if self._provider is None:
            return
        day = datetime.now(UTC).date()
        row = reserve(self._session, day, self._limit, self._provider.name, text)
        if row is None:
            self._texts.clear()
            return
        self._run.queries_used += 1
        wait = self._send(self._provider, row)
        if self._texts and not self.stopped:
            self._sleep(wait)

    def _send(self, provider: SearchProvider, row: SearchQuery) -> float:
        """Send a stored query. Return how long to wait before the next one."""
        try:
            found = provider.search(row.query_text)
        except SearchStoppedError as exc:
            self.stopped = str(exc)
            return 0.0
        except SearchFailedError as exc:
            self._failures += 1
            self.stopped = str(exc) if self._failures >= _MOST_FAILURES else ""
            return min(max(exc.retry_after, _PAUSE_SECONDS), _LONGEST_WAIT)
        fresh = [url for url in found if url_digest(url) not in self._skip]
        settle(self._session, row, len(found), len(fresh))
        self._urls.extend(fresh)
        return _PAUSE_SECONDS
