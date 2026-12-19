"""Fake sites for the runs of search discovery."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, DiscoveryAdapter, TrilhoPerdidoAdapter
from sports_api.discovery import run_discovery
from sports_api.httpclient import FetchResult, RobotsDeniedError
from sports_api.models import Event, ScrapeRun
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from tests.test_pipeline import _draft

NOW = datetime(2027, 1, 10, 8, 0, tzinfo=UTC)
CLUB = "https://clube.example.pt/"
RACE = f"{CLUB}provas/trail-de-faro-2027"
TRAIL = """<h1>Trail de Faro 2027</h1><p>Data: 14 de março de 2027</p>
<p>Trail Longo - 20 km</p><a href="/r/regulamento">Regulamento</a>"""


class Web:
    """Pages by address. A missing page is a 404 and a refused one raises."""

    def __init__(self, pages: dict[str, str], *, refused: str = "", moved: str = "") -> None:
        self.pages = pages
        self.refused = refused
        self.moved = moved
        self.calls: list[str] = []

    def __call__(self, url: str) -> FetchResult:
        """Answer one request."""
        self.calls.append(url)
        if url == self.refused:
            raise RobotsDeniedError(url)
        final = self.moved if self.moved and url.endswith("/moved-trail") else url
        body = self.pages.get(url, "")
        return FetchResult(final, 200 if body else 404, body.encode(), "", False)


def club_race(session: Session, link: str) -> Event:
    """Store a race that a calendar lists and that links to a club."""
    draft = _draft("trilhoperdido")
    draft.name, draft.municipality = "Corrida de Olhão", "Olhão"
    draft.start_date = date(2027, 2, 7)
    draft.source_url = "https://www.trilhoperdido.com/evento/Olhao"
    draft.official_url = draft.source_url
    draft.registration_url = link
    event = upsert_event(session, draft)
    session.commit()
    return event


def discover(session: Session, web: Web, limit: int = 40, now: datetime = NOW) -> ScrapeRun:
    """Run discovery once and return its record."""
    registry: dict[str, Adapter] = {"trilhoperdido": TrilhoPerdidoAdapter()}
    limits = Settings(api_key="test-api-key-0123456789", search_max_urls_per_run=limit)
    run_discovery(session, DiscoveryAdapter(web), registry, now, limits)
    return session.query(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(1).one()
