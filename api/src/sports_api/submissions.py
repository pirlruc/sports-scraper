"""Moderated public event submissions and scrape-run logs."""

import re
import uuid
from datetime import UTC, datetime
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.gazetteer import fill_missing
from sports_api.models import Event, EventSubmission, ScrapeRun, ScrapeRunError
from sports_api.present import ApiError
from sports_api.schemas import ScrapeRunOut, SubmissionIn, SubmissionOut
from sports_api.textutil import normalize_name, series_key, slug_for

_EVENT_TYPES = frozenset({"road", "trail", "walk", "cross_country", "track", "ocr"})
_REGIONS = frozenset({"mainland", "madeira", "azores"})
_PHONE_RE = re.compile(r"(?:\+351[\s-]?)?[29]\d{2}[\s-]?\d{3}[\s-]?\d{3}\b")


def _validate_url(value: str, field_name: str) -> str:
    """Validate an optional http/https URL."""
    cleaned = value.strip()
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username:
        raise ApiError(400, "bad_url", f"{field_name} must be a valid http/https URL")
    return cleaned


def _looks_like_email(token: str) -> bool:
    """Return True when ``token`` has the shape ``local@domain.tld``."""
    local, sep, domain = token.strip(".,;:()<>\"'").partition("@")
    return bool(
        sep and local and "." in domain and not domain.startswith(".") and not domain.endswith(".")
    )


def _reject_pii(value: str, field_name: str) -> None:
    """Reject obvious personal emails or phone numbers in public submissions."""
    has_email = any(_looks_like_email(word) for word in value.split())
    if has_email or _PHONE_RE.search(value):
        raise ApiError(400, "pii_rejected", f"{field_name} must not contain email or phone PII")


def create_submission(session: Session, body: SubmissionIn) -> SubmissionOut:
    """Validate and store a pending race submission.

    Args:
        session: Open database session.
        body: Submitted race metadata.

    Returns:
        The stored pending submission.
    """
    if not 3 <= len(body.name.strip()) <= 300:
        raise ApiError(400, "bad_name", "name must be 3..300 characters")
    if body.event_type not in _EVENT_TYPES:
        raise ApiError(400, "bad_event_type", "event_type is not supported")
    if body.region not in _REGIONS:
        raise ApiError(400, "bad_region", "region is not supported")
    if body.end_date is not None and body.end_date < body.start_date:
        raise ApiError(400, "bad_dates", "end_date cannot precede start_date")
    _reject_pii(body.organizer_name, "organizer_name")
    _reject_pii(body.notes, "notes")
    row = EventSubmission(
        name=body.name.strip(),
        start_date=body.start_date,
        end_date=body.end_date,
        event_type=body.event_type,
        sub_discipline=body.sub_discipline.strip() or body.event_type,
        region=body.region,
        district=body.district.strip(),
        municipality=body.municipality.strip(),
        official_url=_validate_url(body.official_url, "official_url"),
        registration_url=_validate_url(body.registration_url, "registration_url"),
        regulamento_url=_validate_url(body.regulamento_url, "regulamento_url"),
        guia_do_atleta_url=_validate_url(body.guia_do_atleta_url, "guia_do_atleta_url"),
        organizer_name=body.organizer_name.strip(),
        notes=body.notes.strip(),
        status="pending",
    )
    session.add(row)
    session.commit()
    return submission_out(row)


def list_submissions(session: Session, status: str = "") -> list[SubmissionOut]:
    """List submissions newest-first, optionally filtered by status.

    Args:
        session: Open database session.
        status: Optional status filter.

    Returns:
        Up to 200 submissions.
    """
    stmt = select(EventSubmission).order_by(EventSubmission.created_at.desc()).limit(200)
    if status:
        stmt = stmt.where(EventSubmission.status == status)
    return [submission_out(row) for row in session.scalars(stmt).all()]


def approve_submission(
    session: Session, submission_id: uuid.UUID, review_note: str
) -> SubmissionOut:
    """Approve a pending submission and materialize a catalog ``Event``.

    Args:
        session: Open database session.
        submission_id: Submission UUID.
        review_note: Optional operator review note.

    Returns:
        The approved submission with ``approved_event_id``.
    """
    row = _get_pending(session, submission_id)
    normalized = normalize_name(row.name)
    if row.municipality and (
        session.scalars(
            select(Event.id).where(
                Event.normalized_name == normalized,
                Event.start_date == row.start_date,
                Event.municipality == row.municipality,
            )
        ).first()
        is not None
    ):
        raise ApiError(409, "duplicate_event", "matching event already exists")
    district, lat, lon = fill_missing(row.district, None, None, row.municipality)
    slug = _unique_slug(session, row)
    event = Event(
        name=row.name,
        slug=slug,
        normalized_name=normalize_name(row.name),
        search_text=normalize_name(f"{row.name} {row.municipality} {district}"),
        event_type=row.event_type,
        sub_discipline=row.sub_discipline or row.event_type,
        region=row.region,
        district=district,
        municipality=row.municipality,
        latitude=lat,
        longitude=lon,
        coords_precision="municipality" if lat is not None and lon is not None else "none",
        start_date=row.start_date,
        end_date=row.end_date or row.start_date,
        edition_year=row.start_date.year,
        official_url=row.official_url,
        registration_url=row.registration_url,
        regulamento_url=row.regulamento_url,
        guia_do_atleta_url=row.guia_do_atleta_url,
        organizer_name=row.organizer_name,
        series_key=series_key(row.name),
        status="upcoming",
    )
    session.add(event)
    session.flush()
    row.status = "approved"
    row.review_note = review_note.strip()
    row.reviewed_at = datetime.now(UTC)
    row.approved_event_id = event.id
    session.commit()
    return submission_out(row)


def reject_submission(
    session: Session, submission_id: uuid.UUID, review_note: str
) -> SubmissionOut:
    """Reject a pending submission.

    Args:
        session: Open database session.
        submission_id: Submission UUID.
        review_note: Optional operator rejection reason.

    Returns:
        The rejected submission.
    """
    row = _get_pending(session, submission_id)
    row.status = "rejected"
    row.review_note = review_note.strip()
    row.reviewed_at = datetime.now(UTC)
    session.commit()
    return submission_out(row)


def _get_pending(session: Session, submission_id: uuid.UUID) -> EventSubmission:
    """Load a pending submission or raise 404/409."""
    row = session.get(EventSubmission, submission_id)
    if row is None:
        raise ApiError(404, "not_found", "submission was not found")
    if row.status != "pending":
        raise ApiError(409, "already_reviewed", "submission was already reviewed")
    return row


def _unique_slug(session: Session, row: EventSubmission) -> str:
    """Generate a unique slug for an approved submission."""
    base = slug_for(row.name, row.start_date.year, row.municipality)
    slug = base
    suffix = 2
    while session.scalars(select(Event.id).where(Event.slug == slug)).first() is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def list_runs(session: Session) -> list[ScrapeRunOut]:
    """Return the 100 newest scrape runs with their error messages.

    Args:
        session: Open database session.

    Returns:
        Recent scrape run diagnostics.
    """
    runs = list(
        session.scalars(select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(100)).all()
    )
    if not runs:
        return []
    run_ids = [run.id for run in runs]
    error_rows = session.scalars(
        select(ScrapeRunError).where(ScrapeRunError.scrape_run_id.in_(run_ids))
    ).all()
    by_run: dict[uuid.UUID, list[str]] = {}
    for err in error_rows:
        by_run.setdefault(err.scrape_run_id, []).append(err.message)
    return [
        ScrapeRunOut(
            id=str(run.id),
            source_id=run.source_id,
            started_at=run.started_at.isoformat(),
            finished_at=run.finished_at.isoformat() if run.finished_at else None,
            status=run.status,
            error_summary=run.error_summary,
            events_seen=run.events_seen,
            events_new=run.events_new,
            errors=by_run.get(run.id, []),
        )
        for run in runs
    ]


def submission_out(row: EventSubmission) -> SubmissionOut:
    """Convert an ``EventSubmission`` ORM row to ``SubmissionOut``.

    Args:
        row: Stored submission row.

    Returns:
        Typed response model.
    """
    return SubmissionOut(
        id=str(row.id),
        name=row.name,
        start_date=row.start_date.isoformat(),
        end_date=row.end_date.isoformat() if row.end_date else None,
        event_type=row.event_type,
        sub_discipline=row.sub_discipline,
        region=row.region,
        district=row.district,
        municipality=row.municipality,
        official_url=row.official_url,
        registration_url=row.registration_url,
        regulamento_url=row.regulamento_url,
        guia_do_atleta_url=row.guia_do_atleta_url,
        organizer_name=row.organizer_name,
        notes=row.notes,
        status=row.status,
        review_note=row.review_note,
        created_at=row.created_at.isoformat(),
        reviewed_at=row.reviewed_at.isoformat() if row.reviewed_at else None,
        approved_event_id=str(row.approved_event_id) if row.approved_event_id else None,
    )
