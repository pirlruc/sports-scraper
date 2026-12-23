"""Remove cached bodies that no row of ``http_cache`` points to.

A body is written to disk before its row is committed, and a crawl that fails or a row that
is deleted leaves the file behind. The command is `python -m sports_api.cache_prune`, and the
worker runs it once a day.
"""

import hashlib
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.config import Settings, load_settings
from sports_api.db import make_engine, make_session_factory
from sports_api.models_ops import HttpCache

_LOG = logging.getLogger(__name__)
# A body is named after the digest of its address. A temporary file has a dot before it.
_BODY = re.compile(r"\.?[0-9a-f]{64}(\..+)?")
# A file this young may belong to a transaction that has not committed yet.
MIN_AGE = timedelta(hours=1)
EVERY = timedelta(days=1)


def prune_due(last: datetime | None, now: datetime) -> bool:
    """Return whether the daily pruning has not run in the last day.

    Args:
        last: When it last ran, or None.
        now: Current clock.

    Returns:
        True on the first call and again after a day.
    """
    return last is None or now - last >= EVERY


def prune_cache(
    session: Session, cache_dir: Path, now: datetime, min_age: timedelta = MIN_AGE
) -> int:
    """Delete the cached bodies that have no row and are older than ``min_age``.

    Args:
        session: Open database session.
        cache_dir: Folder of the cached bodies. Other files in it are left alone.
        now: Current clock.
        min_age: Youngest age of a file that may be deleted.

    Returns:
        How many files were deleted.
    """
    if not cache_dir.is_dir():
        return 0
    known = {
        hashlib.sha256(url.encode()).hexdigest() for url in session.scalars(select(HttpCache.url))
    }
    cutoff = (now - min_age).timestamp()
    removed = 0
    for path in cache_dir.iterdir():
        if _is_orphan(path, known) and path.stat().st_mtime <= cutoff:
            path.unlink(missing_ok=True)
            removed += 1
    return removed


def _is_orphan(path: Path, known: set[str]) -> bool:
    """Return whether a file looks like a cached body that no row names."""
    return bool(path.is_file() and _BODY.fullmatch(path.name) and path.name not in known)


def main(settings: Settings | None = None) -> int:
    """Prune the cache folder of the settings and log how many files went.

    Args:
        settings: Optional settings. The environment is used when omitted.

    Returns:
        How many files were deleted.
    """
    loaded = settings or load_settings()
    engine = make_engine(loaded)
    try:
        with make_session_factory(engine)() as session:
            removed = prune_cache(session, loaded.cache_dir, datetime.now(UTC))
    finally:
        engine.dispose()
    _LOG.info("pruned %d cached bodies", removed)
    return removed


if __name__ == "__main__":
    main()
