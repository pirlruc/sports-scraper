"""Scrape bookkeeping and the sync queue."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models_base import Base

# Start above 2^32: the numbers below belong to rows that existed before the stamp trigger.
FEED_SEQ = Sequence("event_feed_seq", start=2**32)


class ScrapeRun(Base):
    """One adapter execution."""

    __tablename__ = "scrape_runs"
    __table_args__ = (
        Index("ix_scrape_runs_source_status_started", "source_id", "status", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    error_summary: Mapped[str] = mapped_column(Text, default="")
    events_seen: Mapped[int] = mapped_column(Integer, default=0)
    events_new: Mapped[int] = mapped_column(Integer, default=0)
    raw_cards_found: Mapped[int] = mapped_column(Integer, default=0)
    pages_fetched: Mapped[int] = mapped_column(Integer, default=0)
    queries_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # How many pages search discovery turned down, by reason.
    rejected: Mapped[dict[str, int]] = mapped_column(JSONB, default=dict, server_default="{}")


class ScrapeRunError(Base):
    """A diagnostic row attached to a scrape run."""

    __tablename__ = "scrape_run_errors"
    __table_args__ = (Index("ix_scrape_run_errors_scrape_run_id", "scrape_run_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    scrape_run_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("scrape_runs.id", ondelete="CASCADE")
    )
    message: Mapped[str] = mapped_column(Text)


class HttpCache(Base):
    """Validators for a fetched URL. Bodies live on disk."""

    __tablename__ = "http_cache"

    url: Mapped[str] = mapped_column(Text, primary_key=True)
    etag: Mapped[str] = mapped_column(Text, default="")
    last_modified: Mapped[str] = mapped_column(Text, default="", server_default="")
    body_sha256: Mapped[str] = mapped_column(String(64), default="")
    extraction_sha256: Mapped[str] = mapped_column(String(64), default="")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status_code: Mapped[int] = mapped_column(Integer, default=0)
    # Failures of the model on the current text, and when to try again.
    extraction_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    extraction_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SyncJob(Base):
    """Work queued by the admin route or the scheduler."""

    __tablename__ = "sync_jobs"
    __table_args__ = (
        Index("ix_sync_jobs_created_at", "created_at"),
        Index("sync_jobs_status_kind", "status", "kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[str] = mapped_column(String(40), default="")
    event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")


class JobTick(Base):
    """Last time a scheduled job was enqueued."""

    __tablename__ = "job_ticks"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    last_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EventChange(Base):
    """Change event emitted when key catalog attributes are added or modified."""

    __tablename__ = "event_changes"
    __table_args__ = (
        Index("ix_event_changes_feed_seq", "feed_seq", unique=True),
        Index("ix_event_changes_detected_id", "detected_at", "id"),
        Index("ix_event_changes_event_id", "event_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    change_type: Mapped[str] = mapped_column(String(40))
    old_value: Mapped[str] = mapped_column(Text, default="")
    new_value: Mapped[str] = mapped_column(Text, default="")
    # The database stamps both at commit (trigger event_feed_stamp). The values a session reads
    # back after its own commit are provisional: read the row again for the final ones.
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    feed_seq: Mapped[int] = mapped_column(
        BigInteger, FEED_SEQ, server_default=FEED_SEQ.next_value()
    )


class EventSubmission(Base):
    """Community or organizer race submission awaiting moderation."""

    __tablename__ = "event_submissions"
    __table_args__ = (
        Index("ix_event_submissions_status_created", "status", "created_at"),
        Index("ix_event_submissions_approved_event_id", "approved_event_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    event_type: Mapped[str] = mapped_column(String(40))
    sub_discipline: Mapped[str] = mapped_column(String(40), default="")
    region: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(80), default="")
    municipality: Mapped[str] = mapped_column(String(120), default="")
    official_url: Mapped[str] = mapped_column(Text, default="")
    registration_url: Mapped[str] = mapped_column(Text, default="")
    regulamento_url: Mapped[str] = mapped_column(Text, default="")
    guia_do_atleta_url: Mapped[str] = mapped_column(Text, default="")
    organizer_name: Mapped[str] = mapped_column(String(200), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    review_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("events.id", ondelete="SET NULL"),
        nullable=True,
    )
