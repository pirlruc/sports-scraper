"""Sign of life of the worker, read by the health check of its container."""

import logging
import time
from collections.abc import Callable
from pathlib import Path

from sports_api.httpclient import FetchResult
from sports_api.settings import Settings, load_settings

_LOG = logging.getLogger(__name__)
# A tick can wait 15 minutes after a failure, and one document can take a few more.
_SILENT_SECONDS = 30 * 60


def heartbeat_path(settings: Settings) -> Path:
    """Return the file whose age says when the worker last made progress.

    Args:
        settings: Process settings. The file lives in the cache directory.

    Returns:
        The path of the file.
    """
    return settings.cache_dir / "worker.heartbeat"


def beat(settings: Settings) -> None:
    """Record progress. A disk that refuses the file does not stop the work.

    Args:
        settings: Process settings.
    """
    path = heartbeat_path(settings)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    except OSError as exc:
        _LOG.warning("heartbeat not written: %s", exc)


def beating(
    fetch: Callable[[str], FetchResult], settings: Settings
) -> Callable[[str], FetchResult]:
    """Return a downloader that records progress, so a long crawl stays healthy.

    Args:
        fetch: URL downloader.
        settings: Process settings.

    Returns:
        The same downloader with a heartbeat before each request.
    """

    def fetch_and_beat(url: str) -> FetchResult:
        """Record progress and download."""
        beat(settings)
        return fetch(url)

    return fetch_and_beat


def is_alive(settings: Settings, now: float) -> bool:
    """Return whether the worker made progress recently.

    Args:
        settings: Process settings.
        now: Seconds since the epoch.

    Returns:
        False when the file is missing or older than 30 minutes.
    """
    path = heartbeat_path(settings)
    return path.is_file() and now - path.stat().st_mtime < _SILENT_SECONDS


def main() -> None:
    """Exit with an error when the worker is silent.

    Raises:
        SystemExit: The worker made no progress for 30 minutes.
    """
    if not is_alive(load_settings(), time.time()):
        raise SystemExit("the worker made no progress for 30 minutes")


if __name__ == "__main__":
    main()
