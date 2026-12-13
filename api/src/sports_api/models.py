"""Relational schema for events, results, and the watchlist."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base for the calendar schema."""


class Event(Base):
    """One race weekend, possibly with several distances."""

    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("slug"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300))
    slug: Mapped[str] = mapped_column(String(320))
    normalized_name: Mapped[str] = mapped_column(String(300))
    search_text: Mapped[str] = mapped_column(Text, default="")
    event_type: Mapped[str] = mapped_column(String(40))
    sub_discipline: Mapped[str] = mapped_column(String(40))
    region: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(80), default="")
    municipality: Mapped[str] = mapped_column(String(120), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    edition_year: Mapped[int] = mapped_column(Integer)
    official_url: Mapped[str] = mapped_column(Text, default="")
    registration_url: Mapped[str] = mapped_column(Text, default="")
    regulamento_url: Mapped[str] = mapped_column(Text, default="")
    results_url: Mapped[str] = mapped_column(Text, default="")
    photo_gallery_url: Mapped[str] = mapped_column(Text, default="")
    organizer_name: Mapped[str] = mapped_column(String(200), default="")
    organizer_social_urls: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    poster_image_url: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="upcoming")
    circuits_and_certifications: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    bib_pickup_info: Mapped[str] = mapped_column(Text, default="")
    mandatory_gear_summary: Mapped[str] = mapped_column(Text, default="")
    has_bag_drop: Mapped[bool] = mapped_column(Boolean, default=False)
    has_showers: Mapped[bool] = mapped_column(Boolean, default=False)
    has_shuttle: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_post_race_meal: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_tshirt: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_medal: Mapped[bool] = mapped_column(Boolean, default=False)
    refund_transfer_policy: Mapped[str] = mapped_column(Text, default="")
    results_checksum: Mapped[str] = mapped_column(String(64), default="")
    results_stable_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    distances: Mapped[list["RaceDistance"]] = relationship(back_populates="event")
    windows: Mapped[list["EnrollmentWindow"]] = relationship(back_populates="event")
    sources: Mapped[list["EventSource"]] = relationship(back_populates="event")


class EventSource(Base):
    """A platform URL that contributed fields to an event."""

    __tablename__ = "event_sources"
    __table_args__ = (UniqueConstraint("source_id", "external_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    source_id: Mapped[str] = mapped_column(String(40))
    source_url: Mapped[str] = mapped_column(Text, default="")
    external_id: Mapped[str] = mapped_column(String(120))
    event: Mapped[Event] = relationship(back_populates="sources")


class RaceDistance(Base):
    """One distance inside an event."""

    __tablename__ = "race_distances"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    distance_km: Mapped[float] = mapped_column(Float)
    distance_bucket: Mapped[str] = mapped_column(String(40))
    elevation_gain_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elevation_loss_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_altitude_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    surface_type: Mapped[str] = mapped_column(String(40), default="mixed")
    start_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cutoff_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aid_stations_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gpx_url: Mapped[str] = mapped_column(Text, default="")
    course_map_url: Mapped[str] = mapped_column(Text, default="")
    itra_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    utmb_index_category: Mapped[str] = mapped_column(String(40), default="")
    max_participants: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spots_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event: Mapped[Event] = relationship(back_populates="distances")


class EnrollmentWindow(Base):
    """A priced registration phase."""

    __tablename__ = "enrollment_windows"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE"),
        nullable=True,
    )
    phase_name: Mapped[str] = mapped_column(String(80))
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    price_cents: Mapped[int] = mapped_column(Integer)
    event: Mapped[Event] = relationship(back_populates="windows")


class RaceResult(Base):
    """One athlete row from a timing provider."""

    __tablename__ = "race_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE")
    )
    bib_number: Mapped[str] = mapped_column(String(20), default="")
    athlete_name: Mapped[str] = mapped_column(String(200))
    normalized_athlete_name: Mapped[str] = mapped_column(String(200))
    team_name: Mapped[str] = mapped_column(String(200), default="")
    normalized_team_name: Mapped[str] = mapped_column(String(200), default="")
    gender: Mapped[str] = mapped_column(String(20), default="")
    age_category: Mapped[str] = mapped_column(String(40), default="")
    overall_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finish_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chip_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pace_sec_per_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="finished")
    source_result_url: Mapped[str] = mapped_column(Text, default="")


class HistoricalEventStats(Base):
    """Aggregates recomputed from result rows."""

    __tablename__ = "historical_event_stats"
    __table_args__ = (UniqueConstraint("event_id", "race_distance_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE"),
    )
    finisher_count: Mapped[int] = mapped_column(Integer, default=0)
    dnf_rate_pct: Mapped[float] = mapped_column(Float, default=0)
    winning_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    median_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TrackedEntity(Base):
    """A person or club on the operator watchlist."""

    __tablename__ = "tracked_entities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(20))
    display_name: Mapped[str] = mapped_column(String(200))
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResultLink(Base):
    """A watchlist match or a suggestion that was not auto-linked."""

    __tablename__ = "result_links"
    __table_args__ = (UniqueConstraint("tracked_entity_id", "race_result_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tracked_entity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tracked_entities.id", ondelete="CASCADE"),
    )
    race_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_results.id", ondelete="CASCADE")
    )
    score: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))


class ScrapeRun(Base):
    """One adapter execution."""

    __tablename__ = "scrape_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[str] = mapped_column(String(40))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    error_summary: Mapped[str] = mapped_column(Text, default="")


class ScrapeRunError(Base):
    """A diagnostic row attached to a scrape run."""

    __tablename__ = "scrape_run_errors"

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
    body_sha256: Mapped[str] = mapped_column(String(64), default="")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status_code: Mapped[int] = mapped_column(Integer, default=0)


class SyncJob(Base):
    """Work queued by the admin route or the scheduler."""

    __tablename__ = "sync_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[str] = mapped_column(String(40), default="")
    event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JobTick(Base):
    """Last time a scheduled job was enqueued."""

    __tablename__ = "job_ticks"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    last_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
