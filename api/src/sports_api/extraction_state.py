"""When a document may be sent to the model again."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.httpcache import RETRY, store_cache_row
from sports_api.models_ops import HttpCache

# The wait after each failure. One failure more, and the document waits until it changes.
_WAITS = (timedelta(hours=6), timedelta(days=1), timedelta(days=3))


def is_settled(session: Session, url: str, digest: str, now: datetime) -> bool:
    """Return whether a document needs no reading now.

    Args:
        session: Open database session.
        url: Document URL.
        digest: Digest of its text.
        now: Current time.

    Returns:
        True when this text was read, or when it failed and has to wait.
    """
    row = session.get(HttpCache, url, populate_existing=True)
    if row is None or row.extraction_sha256 == digest:
        return row is not None
    waits = row.extraction_retry_at is not None and row.extraction_retry_at > now
    return waits and row.extraction_sha256 == _retry_mark(digest)


def settle(session: Session, url: str, digest: str) -> None:
    """Record that a text was read.

    Args:
        session: Open database session.
        url: Document URL.
        digest: Digest of its text.
    """
    store_cache_row(
        session,
        url,
        {"extraction_sha256": digest, "extraction_attempts": 0, "extraction_retry_at": None},
    )


def postpone(session: Session, url: str, digest: str, now: datetime) -> None:
    """Record a failure of the model. The fourth one for the same text is the last.

    Args:
        session: Open database session.
        url: Document URL.
        digest: Digest of its text.
        now: Current time.
    """
    failed = _failures(session, url, digest)
    if failed >= len(_WAITS):
        settle(session, url, digest)
        return
    _store_retry(session, url, digest, failed + 1, now + _WAITS[failed])


def wait_for_budget(session: Session, url: str, digest: str, now: datetime) -> None:
    """Record that no call was left today. This is not a failure of the document.

    Args:
        session: Open database session.
        url: Document URL.
        digest: Digest of its text.
        now: Current time.
    """
    today = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    failed = _failures(session, url, digest)
    _store_retry(session, url, digest, failed, today + timedelta(days=1))


def _failures(session: Session, url: str, digest: str) -> int:
    """Count the failures of this text. A changed text starts again."""
    row = session.get(HttpCache, url, populate_existing=True)
    if row is None or row.extraction_sha256 != _retry_mark(digest):
        return 0
    return row.extraction_attempts


def _store_retry(
    session: Session, url: str, digest: str, attempts: int, retry_at: datetime
) -> None:
    """Store when to try again."""
    store_cache_row(
        session,
        url,
        {
            "extraction_sha256": _retry_mark(digest),
            "extraction_attempts": attempts,
            "extraction_retry_at": retry_at,
        },
    )


def _retry_mark(digest: str) -> str:
    """Mark a failed text. The column holds 64 characters."""
    return f"{RETRY}:{digest}"[:64]
