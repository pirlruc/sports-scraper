"""Sitemaps, odd pages, and how discovered races age."""

from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.discovery_store import cede_to_calendars
from sports_api.models import EventSource
from sports_api.pipeline import upsert_event
from sports_api.pipeline_status import mark_calendar
from tests.discoverykit import CLUB, NOW, RACE, TRAIL, Web, club_race, discover
from tests.test_pipeline import _draft


def test_sitemaps_add_pages_beside_known_races(session: Session) -> None:
    """Only the race folder counts, and old pages, other sites, and bad XML do not."""
    club_race(session, "")
    site = "https://www.trilhoperdido.com"
    index = (
        f"<sitemapindex><sitemap><loc>{site}/posts.xml</loc></sitemap>"
        f"<sitemap><loc>{site}/eventos.xml</loc></sitemap>"
        "<sitemap><loc>https://other.example/eventos.xml</loc></sitemap></sitemapindex>"
    )
    rows = (
        ("/evento/Trail-de-Faro", "2027-01-02"),
        ("/evento/Trail-sem-data", ""),
        ("/evento/BTT-de-Beja-2027", ""),
        ("/evento/Trail-de-Viseu-2027", ""),
        ("/evento/Trail-de-Beja-2024", ""),
        ("/evento/Trail-velho", "2020-01-01"),
        ("/noticias/Trail", "2027-01-02"),
    )
    urls = "".join(
        f"<url><loc>{site}{path}</loc><lastmod>{day}</lastmod></url>" for path, day in rows
    )
    web = Web(
        {
            f"{site}/robots.txt": f"User-agent: *\nSitemap: {site}/map.xml\n",
            f"{site}/map.xml": index,
            f"{site}/eventos.xml": f"<urlset>{urls}</urlset>",
            f"{site}/posts.xml": "<!DOCTYPE x [<!ENTITY a 'b'>]><urlset>&a;</urlset>",
            f"{site}/evento/Trail-de-Faro": TRAIL,
        }
    )
    run = discover(session, web)
    assert not [url for url in web.calls if "other.example" in url]
    races = [url.rpartition("/")[2] for url in web.calls if "/evento/" in url]
    assert races == ["Trail-de-Viseu-2027", "Trail-de-Faro"]
    assert run.raw_cards_found == 2


def test_an_odd_page_costs_one_page(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """A parser error is named by its type only, because its text can quote the page."""

    def explode(*_args: object) -> None:
        """Fail like a library would."""
        raise httpx.InvalidURL("https://clube.example.pt/secret")

    monkeypatch.setattr("sports_api.discovery_judge.verify", explode)
    club_race(session, CLUB + "x")
    run = discover(session, Web({CLUB: "<h1>x</h1>"}))
    errors = session.execute(text("SELECT message FROM scrape_run_errors")).scalars().all()
    assert (run.rejected, errors) == ({"error": 1}, ["search_discovery: InvalidURL"])


def test_discovered_races_wait_longer_and_yield_to_calendars(session: Session) -> None:
    """One silent week is normal for discovery. A calendar takes the race over."""
    draft = _draft("search_discovery")
    draft.start_date = date(2027, 3, 14)
    event = upsert_event(session, draft)
    event.last_seen_at = NOW - timedelta(days=10)
    session.commit()
    mark_calendar(session, NOW)
    session.refresh(event)
    assert event.status == "upcoming"
    assert cede_to_calendars(session) == 0
    listed = _draft("lap2go")
    listed.start_date = draft.start_date
    assert upsert_event(session, listed).id == event.id
    assert cede_to_calendars(session) == 1
    session.commit()
    assert [row.source_id for row in session.query(EventSource)] == ["lap2go"]
    assert event.source_count == 1
    event.last_seen_at = NOW - timedelta(days=10)
    session.commit()
    mark_calendar(session, NOW)
    session.refresh(event)
    assert event.status == "unconfirmed"


def test_the_cap_counts_new_pages_only(session: Session) -> None:
    """With a cap of one, the club page is read and its links wait."""
    club_race(session, f"{CLUB}inscrever")
    home = '<h1>Clube</h1><a href="/provas/trail-de-faro-2027">Trail</a>'
    run = discover(session, Web({CLUB: home, RACE: TRAIL}), limit=1)
    assert (run.pages_fetched, run.events_new) == (1, 0)
