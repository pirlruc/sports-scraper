"""No lock and no transaction is held while a site answers."""

from pathlib import Path

from analysiskit import LINK, PAGE
from crawlkit import NOW, FixedAdapter, serve
from sqlalchemy.orm import Session
from test_elevation import _GPX, _distance
from test_pipeline import _draft

from sports_api.analysis import _linked_text
from sports_api.config import Settings
from sports_api.crawl_context import Crawl
from sports_api.crawl_detail import enrich_event
from sports_api.elevation import profile
from sports_api.httpclient import FetchResult
from sports_api.pipeline import open_run, upsert_event


class _Watching:
    """A site that looks at the session of its caller."""

    def __init__(self, session: Session, path: Path, body: bytes) -> None:
        """Store the session and the document."""
        self.session, self.path, self.body = session, path, body
        self.held: list[bool] = []

    def cache_path(self, _target: str) -> Path:
        """Return a file that exists, so the validators are read first."""
        return self.path

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Return the document."""
        self.held.append(self.session.in_transaction())
        return FetchResult(url, 200, self.body, "", False)


def _site(session: Session, tmp_path: Path, body: bytes) -> _Watching:
    """Return a site with a cached body."""
    path = tmp_path / "body"
    path.write_bytes(b"old")
    return _Watching(session, path, body)


def test_a_track(session: Session, tmp_path: Path) -> None:
    """The elevation profile of a distance."""
    row = _distance(session, "https://tracks.example/a.gpx")
    site = _site(session, tmp_path, _GPX)
    assert profile(session, site, row.gpx_url).samples
    assert site.held == [False]


def test_a_regulamento(session: Session, tmp_path: Path) -> None:
    """The document that an operator asks a model to read."""
    event = upsert_event(session, _draft("atrp"))
    event.regulamento_url = LINK
    session.commit()
    site = _site(session, tmp_path, PAGE)
    assert "Regulamento" in _linked_text(session, event, Settings(), site)
    assert site.held == [False]


def test_the_crawler_frees_the_race_before_its_regulamento(session: Session) -> None:
    """An operator can edit the race while the document loads."""
    draft = _draft("atrp")
    draft.regulamento_url = LINK
    event = upsert_event(session, draft)
    session.commit()
    held: list[bool] = []

    def fetch(url: str) -> FetchResult:
        held.append(session.in_transaction())
        return FetchResult(url, 200, PAGE, "", False)

    body = b"<html><body><p>Cronometragem com chip.</p></body></html>"
    page = FetchResult("https://example.test/p", 200, body, "", False)
    crawl = Crawl(session, FixedAdapter(), serve([]), NOW, open_run(session, "atrp"), Settings())
    crawl.fetcher = fetch
    enrich_event(crawl, event, page)
    assert held == [False]
