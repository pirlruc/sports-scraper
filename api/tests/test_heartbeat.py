"""The sign of life behind the health check of the worker."""

import logging
import os
import time
from pathlib import Path

import pytest

from sports_api import heartbeat
from sports_api.heartbeat import beat, beating, heartbeat_path, is_alive
from sports_api.httpclient import FetchResult
from sports_api.settings import Settings


def test_a_worker_is_alive_for_thirty_minutes_after_a_beat(
    settings: Settings, tmp_path: Path
) -> None:
    """A missing or old file means that the worker is silent."""
    mine = settings.model_copy(update={"cache_dir": tmp_path / "new"})
    now = time.time()
    assert not is_alive(mine, now)
    beat(mine)
    os.utime(heartbeat_path(mine), (now, now))
    assert is_alive(mine, now + 29 * 60)
    assert not is_alive(mine, now + 31 * 60)


def test_each_download_is_a_beat(settings: Settings, tmp_path: Path) -> None:
    """A long crawl stays healthy."""
    mine = settings.model_copy(update={"cache_dir": tmp_path})
    page = FetchResult("https://example.test/", 200, b"x", "", False)
    assert beating(lambda _url: page, mine)(page.url) is page
    assert is_alive(mine, time.time())


def test_a_disk_that_refuses_the_file_does_not_stop_the_work(
    settings: Settings,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The failure is logged."""
    # The logging setup of Alembic turns off every logger that exists before it.
    monkeypatch.setattr(logging.getLogger("sports_api.heartbeat"), "disabled", False)
    blocked = tmp_path / "file"
    blocked.write_bytes(b"")
    beat(settings.model_copy(update={"cache_dir": blocked}))
    assert "heartbeat not written" in caplog.text


def test_the_health_check_fails_while_the_worker_is_silent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command of the container ends with an error, then without one."""
    monkeypatch.setenv("CACHE_DIR", str(tmp_path))
    with pytest.raises(SystemExit, match="no progress"):
        heartbeat.main()
    beat(Settings(cache_dir=tmp_path))
    heartbeat.main()
