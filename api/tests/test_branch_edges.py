"""Branches the quality report still counts."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from sports_api.db import session_scope
from sports_api.models import EnrollmentWindow, Event
from sports_api.prose import ProseFields, RulesExtractor, _store
from sports_api.runtime import current_settings, open_session
from sports_api.seed import seed_if_requested
from sports_api.settings import Settings
from sports_api.textutil import slug_for
from tests.callapi import _as_response
from tests.conftest import _database_url


def test_prose_edges() -> None:
    """A heading without a period, an unknown field, and a filled field."""
    refund = RulesExtractor().extract("Reembolso: sem ponto final")
    assert "sem ponto" in refund.refund_transfer_policy
    found = ProseFields(
        mandatory_gear_summary="ja",
        bib_pickup_info="ja",
        refund_transfer_policy="ja",
    )
    _store(found, "other", "novo")
    _store(found, "mandatory_gear_summary", "novo")
    _store(found, "bib_pickup_info", "novo")
    _store(found, "refund_transfer_policy", "novo")
    assert found.mandatory_gear_summary == "ja"


def test_database_url_without_an_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """The fixture probes local Postgres when DATABASE_URL is unset."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _database_url().startswith("postgresql+psycopg://")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://sports:sports@127.0.0.1:54330/sports")
    assert _database_url().endswith("/sports")


def test_client_rejects_a_non_response() -> None:
    """The test helper refuses a value that is not an HTTP response."""
    with pytest.raises(TypeError):
        _as_response(None)


def test_unbound_request_context() -> None:
    """Routes refuse to run before the application binds settings."""
    with pytest.raises(RuntimeError):
        current_settings()
    with pytest.raises(RuntimeError):
        next(open_session())


def test_seed_refreshes_a_stale_window(settings: Settings) -> None:
    """A restarted demo keeps a registration that still closes this week."""
    seeded = settings.model_copy(update={"seed_demo": True})
    slug = slug_for("Trail da Serra Ficticia", 2026, "Sintra")
    seed_if_requested(seeded)
    with session_scope(seeded) as session:
        event = session.scalars(select(Event).where(Event.slug == slug)).one()
        window = session.scalars(
            select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
        ).one()
        window.closes_at = datetime.now(UTC) - timedelta(days=1)
        session.commit()
    seed_if_requested(seeded)
    with session_scope(seeded) as session:
        event = session.scalars(select(Event).where(Event.slug == slug)).one()
        window = session.scalars(
            select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
        ).one()
        assert window.closes_at > datetime.now(UTC)


def test_seed_ignores_a_demo_without_a_window(settings: Settings) -> None:
    """Refreshing a demo that has no registration window leaves it alone."""
    seeded = settings.model_copy(update={"seed_demo": True})
    slug = slug_for("Trail da Serra Ficticia", 2026, "Sintra")
    seed_if_requested(seeded)
    with session_scope(seeded) as session:
        event = session.scalars(select(Event).where(Event.slug == slug)).one()
        window = session.scalars(
            select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
        ).one()
        session.delete(window)
        session.commit()
    seed_if_requested(seeded)
    with session_scope(seeded) as session:
        event = session.scalars(select(Event).where(Event.slug == slug)).one()
        found = session.scalars(
            select(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id)
        ).first()
        assert found is None
