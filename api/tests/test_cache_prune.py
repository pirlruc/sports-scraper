"""Cached bodies that no row names are removed, and nothing else is."""

import hashlib
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api import cache_prune
from sports_api.config import Settings
from sports_api.httpcache import store_cache_row
from sports_api.models_ops import HttpCache

NOW = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)


def _digest(url: str) -> str:
    """Name a body the way SafeClient does."""
    return hashlib.sha256(url.encode()).hexdigest()


def _file(folder: Path, name: str, age: timedelta) -> Path:
    """Write a file that is ``age`` old."""
    path = folder / name
    path.write_bytes(b"x")
    moment = (NOW - age).timestamp()
    os.utime(path, (moment, moment))
    return path


def test_old_bodies_without_a_row_are_deleted(session: Session, tmp_path: Path) -> None:
    """A body with a row stays, a young one stays, and a foreign file stays."""
    store_cache_row(session, "https://a.test/known", {"etag": "x"})
    session.commit()
    known = _file(tmp_path, _digest("https://a.test/known"), timedelta(days=9))
    orphan = _file(tmp_path, _digest("https://a.test/gone"), timedelta(days=9))
    leftover = _file(tmp_path, f".{_digest('https://a.test/half')}.tmp1", timedelta(days=9))
    young = _file(tmp_path, _digest("https://a.test/new"), timedelta(minutes=5))
    foreign = _file(tmp_path, "heartbeat", timedelta(days=9))
    (tmp_path / "folder").mkdir()
    assert cache_prune.prune_cache(session, tmp_path, NOW) == 2
    assert [known.exists(), young.exists(), foreign.exists()] == [True, True, True]
    assert [orphan.exists(), leftover.exists()] == [False, False]
    assert session.query(HttpCache).count() == 1


def test_a_missing_folder_is_nothing_to_do(session: Session, tmp_path: Path) -> None:
    """The first run can come before any fetch."""
    assert cache_prune.prune_cache(session, tmp_path / "none", NOW) == 0


def test_pruning_runs_once_a_day() -> None:
    """The worker asks this on every tick."""
    assert cache_prune.prune_due(None, NOW)
    assert not cache_prune.prune_due(NOW - timedelta(hours=23, minutes=59), NOW)
    assert cache_prune.prune_due(NOW - timedelta(days=1), NOW)


def test_the_command_prunes_the_folder_of_the_settings(
    session: Session, settings: Settings, tmp_path: Path
) -> None:
    """`python -m sports_api.cache_prune` reads the same settings as the API."""
    old = datetime.now(UTC) - timedelta(days=2)
    orphan = tmp_path / _digest("https://a.test/gone")
    orphan.write_bytes(b"x")
    os.utime(orphan, (old.timestamp(), old.timestamp()))
    assert cache_prune.main(settings.model_copy(update={"cache_dir": tmp_path})) == 1
    assert not orphan.exists()


def test_a_page_that_nobody_reads_leaves_the_cache(session: Session, tmp_path: Path) -> None:
    """Its row goes after half a year, and its body with it."""
    ages = {"https://a.test/old": 181, "https://a.test/kept": 179}
    files = {}
    for url, days in ages.items():
        store_cache_row(session, url, {"etag": "x", "fetched_at": NOW - timedelta(days=days)})
        files[url] = _file(tmp_path, _digest(url), timedelta(days=days))
    session.commit()
    assert cache_prune.prune_cache(session, tmp_path, NOW) == 1
    session.rollback()
    assert [row.url for row in session.query(HttpCache).all()] == ["https://a.test/kept"]
    assert [path.exists() for path in files.values()] == [False, True]
