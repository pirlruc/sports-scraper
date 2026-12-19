"""Conditional fetches backed by the ``http_cache`` table and bodies on disk."""

import hashlib
import os
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.httpclient import FetchResult
from sports_api.models_ops import HttpCache


class CachingClient(Protocol):
    """The SafeClient methods a conditional fetch needs."""

    def fetch(self, url: str, etag: str = "") -> FetchResult:
        """Fetch."""

    def cache_path(self, url: str) -> Path:
        """Cache path."""


def fetch_cached(session: Session, client: CachingClient, url: str) -> FetchResult:
    """Fetch a URL, reusing the stored body when the server says it is unchanged.

    Args:
        session: Open database session. The caller commits.
        client: Client that checks the address and caps the body.
        url: Absolute URL.

    Returns:
        The response. A 304 is returned as a 200 with the stored body and
        ``from_cache`` set.
    """
    stored = session.get(HttpCache, url)
    path = client.cache_path(url)
    etag = stored.etag if stored is not None and path.is_file() else ""
    result = client.fetch(url, etag)
    if result.status_code == 304 and path.is_file():
        return FetchResult(result.url, 200, path.read_bytes(), etag, True)
    if result.status_code == 200 and result.body:
        if result.etag:
            _write_atomic(path, result.body)
        _remember(session, url, result)
    return result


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


def _remember(session: Session, url: str, result: FetchResult) -> None:
    """Store the validators of a 200 response."""
    fields = {
        "etag": result.etag,
        "body_sha256": hashlib.sha256(result.body).hexdigest(),
        "fetched_at": datetime.now(UTC),
        "status_code": result.status_code,
    }
    stmt = pg_insert(HttpCache).values(url=url, **fields)
    session.execute(
        stmt.on_conflict_do_update(index_elements=[HttpCache.url], set_=fields),
        execution_options={"populate_existing": True},
    )
