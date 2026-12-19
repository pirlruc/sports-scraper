"""The identity of search discovery among the sources. It has no calendar."""

from collections.abc import Callable
from datetime import UTC, datetime

from sports_api.adapters_types import CalendarAdapter, EventDraft
from sports_api.discovery_page import SOURCE_ID, verify
from sports_api.httpclient import FetchResult
from sports_api.search_provider import SearchProvider


class DiscoveryAdapter(CalendarAdapter):
    """Races found on pages that no listed calendar carries."""

    source_id = SOURCE_ID

    def __init__(
        self,
        fetch: Callable[[str], FetchResult] | None = None,
        *,
        enabled: bool = True,
        minimum: int = 6,
        search: SearchProvider | None = None,
    ) -> None:
        """Store the downloader and the limits.

        Args:
            fetch: Downloader that stores nothing it reads. Without one the source is off.
            enabled: False stops every request of the source.
            minimum: Lowest confidence accepted, from 0 to 10.
            search: Official search API. Without one, only links and sitemaps are used.
        """
        self.fetch = fetch
        self.enabled = enabled and fetch is not None
        self.minimum = minimum
        self.search = search

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Read the race of one page, when it is sure enough.

        Args:
            page: Fetched page.

        Returns:
            One draft, or nothing.
        """
        draft = verify(page, datetime.now(UTC).date(), self.minimum).draft
        return [] if draft is None else [draft]
