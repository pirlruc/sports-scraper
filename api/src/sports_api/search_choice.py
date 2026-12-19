"""Pick the search API that the settings name."""

import httpx

from sports_api.search_brave import BraveSearch
from sports_api.search_provider import SearchProvider
from sports_api.search_tavily import TavilySearch
from sports_api.settings import Settings


def search_provider(
    settings: Settings, transport: httpx.BaseTransport | None = None
) -> SearchProvider | None:
    """Return the configured search API.

    Args:
        settings: Provider, key, and daily limit.
        transport: Optional transport for offline tests.

    Returns:
        The provider, or None without a key or with a limit of zero.
    """
    key = settings.search_api_key.get_secret_value().strip()
    if not key or settings.search_max_queries_per_day == 0:
        return None
    if settings.search_provider == "brave":
        return BraveSearch(key, transport)
    return TavilySearch(key, transport)
