"""Conditional fetches backed by the ``http_cache`` table and bodies on disk."""

import hashlib
import os
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.httpclient import FetchResult
from sports_api.models_ops import HttpCache

RETRY = "retry"


class CachingClient(Protocol):
    """The SafeClient methods a conditional fetch needs."""

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Fetch."""

    def cache_path(self, url: str) -> Path:
        """Cache path."""


def fetch_cached(
    session: Session, client: CachingClient, url: str, *, release: bool = False
) -> FetchResult:
    """Fetch a URL, reusing the stored body when the server says it is unchanged.

    Args:
        session: Open database session. The caller commits.
        client: Client that checks the address and caps the body.
        url: Absolute URL.
        release: Commit before the request, so no connection to the database waits for a site.

    Returns:
        The response. A 304 is returned as a 200 with the stored body and
        ``from_cache`` set.
    """
    path = client.cache_path(url)
    known = _validators(session, url) if path.is_file() else ("", "")
    if release:
        session.commit()
    result = client.fetch(url, *known)
    if any(known) and result.status_code == 304:
        store_cache_row(session, url, {"fetched_at": datetime.now(UTC)})
        return FetchResult(result.url, 200, path.read_bytes(), known[0], True, known[1])
    if result.status_code == 200 and result.body:
        _remember(session, url, result, path)
    return result


def _validators(session: Session, url: str) -> tuple[str, str]:
    """Return the stored ETag and Last-Modified of a URL."""
    stored = session.get(HttpCache, url, populate_existing=True)
    return (stored.etag, stored.last_modified) if stored is not None else ("", "")


def cached_fetcher(session: Session, client: CachingClient) -> Callable[[str], FetchResult]:
    """Bind a session and client into a one-argument fetcher.

    Args:
        session: Open database session.
        client: Client that checks the address and caps the body.

    Returns:
        A fetcher that sends validators when it has them.
    """

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        return fetch_cached(session, client, url)

    return fetch


def due_first(
    session: Session, urls: list[str], fresh_since: dict[str, datetime], now: datetime
) -> list[str]:
    """Order URLs so the ones never read or read longest ago come first.

    Args:
        session: Open database session.
        urls: Candidate document URLs.
        fresh_since: For each URL, the instant after which a past fetch still counts.
        now: Current time.

    Returns:
        URLs that need a fetch. A URL whose extraction failed needs one after its wait.
    """
    rows = session.scalars(
        select(HttpCache).where(HttpCache.url.in_(urls)).execution_options(populate_existing=True)
    ).all()
    seen = {row.url: row for row in rows}
    never = [url for url in urls if url not in seen]
    again = [
        row
        for url, row in seen.items()
        if row.fetched_at < fresh_since[url] or _retry_is_due(row, now)
    ]
    again.sort(key=lambda row: row.fetched_at)
    return never + [row.url for row in again]


def _retry_is_due(row: HttpCache, now: datetime) -> bool:
    """Return whether the model failed on a document and its wait is over."""
    if not row.extraction_sha256.startswith(RETRY):
        return False
    return row.extraction_retry_at is None or row.extraction_retry_at <= now


def _write_atomic(path: Path, data: bytes) -> None:
    """Write bytes atomically into the cache directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def _remember(session: Session, url: str, result: FetchResult, path: Path) -> None:
    """Store a 200 response. The body is only useful with a validator."""
    if result.etag or result.last_modified:
        _write_atomic(path, result.body)
    store_cache_row(
        session,
        url,
        {
            "etag": result.etag,
            "last_modified": result.last_modified,
            "body_sha256": hashlib.sha256(result.body).hexdigest(),
            "fetched_at": datetime.now(UTC),
            "status_code": result.status_code,
        },
    )


def store_cache_row(
    session: Session, url: str, fields: dict[str, str | int | datetime | None]
) -> None:
    """Insert or update one cache row.

    Args:
        session: Open database session. The caller commits.
        url: Document URL.
        fields: Columns to set.
    """
    stmt = pg_insert(HttpCache).values(url=url, **fields)
    session.execute(stmt.on_conflict_do_update(index_elements=[HttpCache.url], set_=fields))
