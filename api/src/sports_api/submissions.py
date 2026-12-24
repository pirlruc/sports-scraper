"""Moderated public event submissions."""

import re
import uuid
from datetime import UTC, datetime
from urllib.parse import unquote

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from sports_api.attributes import competitions_in_name
from sports_api.config import load_settings
from sports_api.editions import edition_and_key
from sports_api.gazetteer import fill_missing
from sports_api.matching import Race, limits_from, linked_event
from sports_api.models import Event, EventSubmission
from sports_api.pipeline import unique_event_slug
from sports_api.present import ApiError
from sports_api.schemas import SubmissionIn, SubmissionOut
from sports_api.textutil import normalize_name, slug_for
from sports_api.urls import require_http_url
from sports_api.worker_lock import wait_for_the_worker

_EVENT_TYPES = frozenset({"road", "trail", "walk", "cross_country", "track", "ocr"})
_REGIONS = frozenset({"mainland", "madeira", "azores"})
# The last nine digits of a longer number, such as the one of an event in an address, are no phone.
_PHONE_RE = re.compile(r"(?<!\d)(?:(?:\+|00)?351[\s-]?)?[29]\d{2}[\s-]?\d{3}[\s-]?\d{3}\b")


# A free text has words. An address has a query with ``name=value`` pairs.
_WORDS = re.compile(r"[\s&=?/;]+")
_FREE_TEXT = ("name", "sub_discipline", "district", "municipality", "organizer_name", "notes")
_URLS = ("official_url", "registration_url", "regulamento_url", "guia_do_atleta_url")


def _looks_like_email(token: str) -> bool:
    """Return True when ``token`` has the shape ``local@domain.tld``."""
    local, sep, domain = token.strip(".,;:()<>\"'").partition("@")
    return bool(
        sep and local and "." in domain and not domain.startswith(".") and not domain.endswith(".")
    )


def _reject_pii(value: str, field_name: str) -> None:
    """Reject obvious personal emails or phone numbers in public submissions."""
    has_email = any(_looks_like_email(word) for word in _WORDS.split(unquote(value)))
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
    for field in (*_FREE_TEXT, *_URLS):
        _reject_pii(getattr(body, field), field)
    row = EventSubmission(
        name=body.name.strip(),
        start_date=body.start_date,
        end_date=body.end_date,
        event_type=body.event_type,
        sub_discipline=body.sub_discipline.strip() or body.event_type,
        region=body.region,
        district=body.district.strip(),
        municipality=body.municipality.strip(),
        official_url=require_http_url(body.official_url, "official_url", ApiError),
        registration_url=require_http_url(body.registration_url, "registration_url", ApiError),
        regulamento_url=require_http_url(body.regulamento_url, "regulamento_url", ApiError),
        guia_do_atleta_url=require_http_url(
            body.guia_do_atleta_url, "guia_do_atleta_url", ApiError
        ),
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

    Raises:
        ApiError: The submission is missing or was reviewed, a matching event exists, or a
            crawl holds the catalog (409 ``catalog_busy``).
    """
    wait_for_the_worker(session)
    row = _get_pending(session, submission_id)
    race = Race(row.name, row.start_date, row.municipality, row.region)
    if linked_event(session, race, limits_from(load_settings())) is not None:
        raise ApiError(409, "duplicate_event", "matching event already exists")
    district, lat, lon = fill_missing(row.district, None, None, row.municipality)
    slug = unique_event_slug(session, slug_for(row.name, row.start_date.year, row.municipality))
    edition, key = edition_and_key(row.name)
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
        series_key=key,
        edition_number=edition,
        competitions=competitions_in_name(row.name),
        status="upcoming",
    )
    session.add(event)
    try:
        session.flush()
    except IntegrityError as exc:
        # Another writer stored the same race between the check above and this insert.
        session.rollback()
        raise ApiError(409, "duplicate_event", "matching event already exists") from exc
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
    stmt = select(EventSubmission).where(EventSubmission.id == submission_id)
    # The row stays locked until the commit, so two operators cannot approve it twice.
    row = session.scalars(stmt.with_for_update().execution_options(populate_existing=True)).first()
    if row is None:
        raise ApiError(404, "not_found", "submission was not found")
    if row.status != "pending":
        raise ApiError(409, "already_reviewed", "submission was already reviewed")
    return row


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
