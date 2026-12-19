"""The run history that the operator reads."""

import uuid

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from sports_api.adapters_types import DISCOVERY_ID
from sports_api.models import ScrapeRun, ScrapeRunError
from sports_api.schema_health import DiscoveryRunOut, RejectionOut, ScrapeRunOut

_LIMIT = 100


def list_runs(session: Session) -> list[ScrapeRunOut]:
    """Return the 100 newest calendar runs with their error messages.

    Args:
        session: Open database session.

    Returns:
        Runs of every source except search discovery, newest first.
    """
    runs, errors = _newest(session, ScrapeRun.source_id != DISCOVERY_ID)
    return [
        ScrapeRunOut(
            id=str(run.id),
            source_id=run.source_id,
            started_at=run.started_at.isoformat(),
            finished_at=_finished(run),
            status=run.status,
            error_summary=run.error_summary,
            events_seen=run.events_seen,
            events_new=run.events_new,
            raw_cards_found=run.raw_cards_found,
            pages_fetched=run.pages_fetched,
            errors=errors.get(run.id, []),
        )
        for run in runs
    ]


def list_discovery_runs(session: Session) -> list[DiscoveryRunOut]:
    """Return the 100 newest search discovery runs, most frequent rejection first.

    Args:
        session: Open database session.

    Returns:
        Search discovery runs, newest first.
    """
    runs, errors = _newest(session, ScrapeRun.source_id == DISCOVERY_ID)
    return [
        DiscoveryRunOut(
            id=str(run.id),
            started_at=run.started_at.isoformat(),
            finished_at=_finished(run),
            status=run.status,
            error_summary=run.error_summary,
            queries_used=run.queries_used,
            candidates=run.raw_cards_found,
            pages_fetched=run.pages_fetched,
            events_seen=run.events_seen,
            events_new=run.events_new,
            rejected=[
                RejectionOut(reason=reason, pages=pages)
                for reason, pages in sorted(run.rejected.items(), key=lambda item: -item[1])
            ],
            errors=errors.get(run.id, []),
        )
        for run in runs
    ]


def _newest(
    session: Session, wanted: ColumnElement[bool]
) -> tuple[list[ScrapeRun], dict[uuid.UUID, list[str]]]:
    """Return the newest wanted runs, and their error messages by run."""
    query = select(ScrapeRun).where(wanted).order_by(ScrapeRun.started_at.desc()).limit(_LIMIT)
    runs = list(session.scalars(query).all())
    rows = session.scalars(
        select(ScrapeRunError).where(ScrapeRunError.scrape_run_id.in_([run.id for run in runs]))
    ).all()
    errors: dict[uuid.UUID, list[str]] = {}
    for row in rows:
        errors.setdefault(row.scrape_run_id, []).append(row.message)
    return runs, errors


def _finished(run: ScrapeRun) -> str | None:
    """Return when the run ended, or nothing while it is open."""
    return run.finished_at.isoformat() if run.finished_at else None
