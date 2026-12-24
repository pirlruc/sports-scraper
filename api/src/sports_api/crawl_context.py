"""What every step of one source scrape needs."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from sports_api.adapters import CalendarAdapter
from sports_api.config import Settings
from sports_api.httpclient import FetchResult, HttpStatusError, host_is_denied
from sports_api.httpclient_guard import host_needs_opt_in
from sports_api.models_ops import ScrapeRun
from sports_api.pipeline import add_run_error

Fetcher = Callable[[str], FetchResult]


@dataclass
class Crawl:
    """What every step of one source scrape needs."""

    session: Session
    adapter: CalendarAdapter
    fetcher: Fetcher
    now: datetime
    run: ScrapeRun
    settings: Settings | None = None
    # Whether any calendar page parsed, or was rightly empty.
    understood: bool = False
    # Whether the run already said that the budget of the model is spent.
    budget_spent: bool = False

    def fetch(self, url: str) -> FetchResult | None:
        """Fetch a linked page. A failure is recorded on the run.

        Args:
            url: Absolute URL.

        Returns:
            The page, or None when it cannot be read.
        """
        page, error = fetch_page(self.fetcher, url)
        if error is not None:
            self.fail(url, error)
        return page

    def fail(self, where: str, error: Exception) -> None:
        """Record one failure on the run.

        Args:
            where: URL or identifier that failed.
            error: The failure.
        """
        text = str(error)
        add_run_error(self.session, self.run, text if where in text else f"{where}: {text}")


def url_is_denied(url: str, settings: Settings | None = None) -> bool:
    """Return True when the URL host or a parent domain is denied.

    Args:
        url: Absolute URL.
        settings: Tells whether the operator opted in to Tier 1B hosts.

    Returns:
        True when the page must not be requested.
    """
    host = urlparse(url).hostname or ""
    closed = settings is not None and not settings.scraper_private_noncommercial
    return host_is_denied(host) or (closed and host_needs_opt_in(host))


def fetch_page(fetcher: Fetcher, url: str) -> tuple[FetchResult | None, Exception | None]:
    """Fetch a document. Anything but a 200 is an error, never a page to parse.

    Args:
        fetcher: URL downloader.
        url: Absolute URL.

    Returns:
        The page and no error, or no page and the error.
    """
    try:
        page = fetcher(url)
    except Exception as exc:
        return None, exc
    if page.status_code != 200:
        return None, HttpStatusError(f"{url}: HTTP {page.status_code}")
    return page, None
