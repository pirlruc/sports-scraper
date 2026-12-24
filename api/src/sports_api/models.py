"""Relational schema for the zero-PII race catalog."""

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sports_api.models_base import Base
from sports_api.models_children import EnrollmentWindow, EventSource, RaceDistance
from sports_api.models_llm import LlmProfile, LlmUsage
from sports_api.models_merge import EventAlias, MergeDismissal
from sports_api.models_ops import (
    EventChange,
    EventSubmission,
    HttpCache,
    JobTick,
    ScrapeRun,
    ScrapeRunError,
    SyncJob,
)
from sports_api.tidy import shown_name


class Event(Base):
    """One race weekend, possibly with several distances."""

    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("slug"),
        Index("events_district", "district"),
        Index(
            "events_normalized_name_trgm",
            "normalized_name",
            postgresql_using="gin",
            postgresql_ops={"normalized_name": "gin_trgm_ops"},
        ),
        Index("events_region", "region"),
        Index(
            "events_search_trgm",
            "search_text",
            postgresql_using="gin",
            postgresql_ops={"search_text": "gin_trgm_ops"},
        ),
        Index("events_start_date_id", "start_date", "id"),
        Index("ix_events_event_type", "event_type"),
        Index("ix_events_is_youth", "is_youth"),
        Index("ix_events_municipality", "municipality"),
        Index("ix_events_normalized_name_id", "normalized_name", "id"),
        Index("ix_events_price_min_cents", "price_min_cents"),
        Index("ix_events_series_key", "series_key"),
        Index("ix_events_status", "status"),
        Index("ix_events_updated_at", "updated_at"),
        Index(
            "events_dedup",
            "normalized_name",
            "start_date",
            "municipality",
            unique=True,
            postgresql_where=text("municipality::text <> ''"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300))
    # The same name with better case, accents, and punctuation. The source name finds the event.
    display_name: Mapped[str] = mapped_column(String(300), default="", server_default="")
    slug: Mapped[str] = mapped_column(String(320))
    normalized_name: Mapped[str] = mapped_column(String(300))
    search_text: Mapped[str] = mapped_column(Text, default="")
    event_type: Mapped[str] = mapped_column(String(40))
    sub_discipline: Mapped[str] = mapped_column(String(40))
    region: Mapped[str] = mapped_column(String(20))
    district: Mapped[str] = mapped_column(String(80), default="")
    municipality: Mapped[str] = mapped_column(String(120), default="")
    # The village or parish, when the race is not in the main town.
    locality: Mapped[str] = mapped_column(String(120), default="", server_default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    edition_year: Mapped[int] = mapped_column(Integer)
    official_url: Mapped[str] = mapped_column(Text, default="")
    registration_url: Mapped[str] = mapped_column(Text, default="")
    regulamento_url: Mapped[str] = mapped_column(Text, default="")
    guia_do_atleta_url: Mapped[str] = mapped_column(Text, default="")
    news_url: Mapped[str] = mapped_column(Text, default="")
    results_url: Mapped[str] = mapped_column(Text, default="")
    results_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    photo_gallery_url: Mapped[str] = mapped_column(Text, default="")
    organizer_name: Mapped[str] = mapped_column(String(200), default="")
    organizer_social_urls: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    coords_precision: Mapped[str] = mapped_column(String(20), default="none")
    extracted_by_model: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(40), default="upcoming")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    series_key: Mapped[str] = mapped_column(String(300), default="")
    start_time: Mapped[time | None] = mapped_column(Time(), nullable=True)
    price_min_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    price_max_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    competitions: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    edition_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    timing_provider: Mapped[str] = mapped_column(String(40), default="")
    has_chip_timing: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    has_pacers: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_youth: Mapped[bool] = mapped_column(Boolean, default=False)
    source_count: Mapped[int] = mapped_column(Integer, default=0)
    circuits_and_certifications: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    # Series that the race counts for, by name.
    circuits: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list, server_default="{}")
    bib_pickup_info: Mapped[str] = mapped_column(Text, default="")
    start_place: Mapped[str] = mapped_column(Text, default="")
    mandatory_gear_summary: Mapped[str] = mapped_column(Text, default="")
    has_bag_drop: Mapped[bool] = mapped_column(Boolean, default=False)
    has_showers: Mapped[bool] = mapped_column(Boolean, default=False)
    has_shuttle: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_post_race_meal: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_tshirt: Mapped[bool] = mapped_column(Boolean, default=False)
    includes_medal: Mapped[bool] = mapped_column(Boolean, default=False)
    refund_transfer_policy: Mapped[str] = mapped_column(Text, default="")
    # Names from ``locks.LOCKS``. A crawl does not change these.
    locked_fields: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    distances: Mapped[list["RaceDistance"]] = relationship(back_populates="event")
    windows: Mapped[list["EnrollmentWindow"]] = relationship(back_populates="event")
    sources: Mapped[list["EventSource"]] = relationship(back_populates="event")

    @property
    def title(self) -> str:
        """The name to show. A tidied one counts only while it spells the same name."""
        return shown_name(self.name, self.display_name)


# The sort by price puts unpriced races last. The index has the same expression, and the id
# last, so the keyset page reads the index in order (SQL-KEY-003).
UNPRICED_CENTS = 2_000_000_000
Index("ix_events_price_sort", func.coalesce(Event.price_min_cents, UNPRICED_CENTS), Event.id)


__all__ = [
    "UNPRICED_CENTS",
    "Base",
    "EnrollmentWindow",
    "Event",
    "EventAlias",
    "EventChange",
    "EventSource",
    "EventSubmission",
    "HttpCache",
    "JobTick",
    "LlmProfile",
    "LlmUsage",
    "MergeDismissal",
    "RaceDistance",
    "ScrapeRun",
    "ScrapeRunError",
    "SyncJob",
]
