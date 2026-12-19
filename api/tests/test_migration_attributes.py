"""The migration that fills editions and series keys of stored rows."""

import os

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

from sports_api.db import make_engine
from sports_api.models import SyncJob
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from tests.test_editions import CASES
from tests.test_pipeline import _draft

_READ = text(
    "SELECT e.name, e.edition_number, e.series_key, d.is_youth, e.updated_at > '2026-01-02' "
    "FROM events e JOIN race_distances d ON d.event_id = e.id"
)


def _store_cases(session: Session) -> None:
    """Store one event for each name that the parser test lists."""
    for index, (name, _edition, _key) in enumerate(CASES):
        draft = _draft("werun", municipality=f"Vila {index}")
        draft.name = name
        draft.external_id = str(index)
        draft.source_url = f"https://example.test/{index}"
        upsert_event(session, draft)
    session.commit()
    session.close()


def _old_key(link: Connection, name: str) -> str:
    """Return the key that the earlier revision has for a name."""
    query = text("SELECT series_key FROM events WHERE name = :name")
    return str(link.scalar(query, {"name": name}))


def test_stored_rows_get_the_keys_of_this_release(session: Session, settings: Settings) -> None:
    """The frozen parser in the migration agrees with the application, both ways."""
    _store_cases(session)
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        command.downgrade(config, "f1a7c2d94e30")
        with engine.begin() as link:
            assert _old_key(link, "27ª Corrida do Tejo") == "corrida do tejo"
            assert _old_key(link, "XII Trail de Sicó") == "xii trail de sico"
            link.execute(text("UPDATE events SET updated_at = '2026-01-01'"))
        command.upgrade(config, "head")
        with engine.connect() as link:
            rows = {str(row[0]): tuple(row[1:]) for row in link.execute(_READ)}
    finally:
        command.upgrade(config, "head")
        engine.dispose()
    for name, edition, key in CASES:
        assert rows[name][:3] == (edition, key, "Kids" in name), name
    # A row that already had its key is not sent again to clients that sync by date.
    assert rows["27ª Corrida do Tejo"][3] is True
    assert rows["v trail"][3] is False


def test_island_events_move_to_the_official_point(session: Session, settings: Settings) -> None:
    """A point from the municipality moves. An exact point of the source stays."""
    placed = _draft("werun", municipality="Funchal")
    exact = _draft("xistarca", municipality="Machico")
    exact.name, exact.latitude, exact.longitude = "Exata", 32.7, -16.8
    upsert_event(session, placed)
    upsert_event(session, exact)
    session.commit()
    session.close()
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        command.downgrade(config, "a2b8d3e05f41")
        with engine.begin() as link:
            link.execute(text("UPDATE events SET latitude = 32.666 WHERE name <> 'Exata'"))
        command.upgrade(config, "head")
        with engine.connect() as link:
            read = text("SELECT municipality, latitude FROM events ORDER BY municipality")
            rows = [tuple(row) for row in link.execute(read)]
    finally:
        command.upgrade(config, "head")
        engine.dispose()
    assert rows == [("Funchal", 32.67884), ("Machico", 32.7)]


def test_jobs_that_never_ran_are_closed(session: Session, settings: Settings) -> None:
    """Old presses of the sync button must not start together after the upgrade."""
    session.add_all([SyncJob(kind=kind, status="queued") for kind in ("full", "events")])
    session.commit()
    session.close()
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    engine = make_engine(settings)
    try:
        command.downgrade(config, "b7c9e4f16a52")
        command.upgrade(config, "head")
        with engine.connect() as link:
            rows = link.execute(text("SELECT kind, status FROM sync_jobs ORDER BY kind"))
            states = [tuple(row) for row in rows]
    finally:
        command.upgrade(config, "head")
        engine.dispose()
    assert states == [("events", "queued"), ("full", "error")]
