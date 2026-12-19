"""Saved pages. The markup is the sites' own, the events are fictional."""

from datetime import date
from pathlib import Path

from sports_api.adapters import DistanceDraft
from sports_api.httpclient import FetchResult

_ROOT = Path(__file__).with_name("fixtures")


def saved(name: str, url: str) -> FetchResult:
    """Return a saved page as if it had been fetched.

    Args:
        name: File under ``tests/fixtures``.
        url: Address the page claims.

    Returns:
        A 200 response.
    """
    return FetchResult(url, 200, (_ROOT / name).read_bytes(), "", False)


def prices(race: DistanceDraft) -> list[tuple[date | None, date, int]]:
    """Return the opening day, closing day, and cents of each phase.

    Args:
        race: Parsed distance.

    Returns:
        One tuple per phase.
    """
    return [
        (tier.opens_at.date() if tier.opens_at else None, tier.closes_at.date(), tier.price_cents)
        for tier in race.windows
    ]
