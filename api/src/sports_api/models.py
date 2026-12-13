"""Relational schema for events, results, and the watchlist."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sports_api.models_base import Base
from sports_api.models_children import EnrollmentWindow, EventSource, RaceDistance
from sports_api.models_ops import HttpCache, JobTick, ScrapeRun, ScrapeRunError, SyncJob
from sports_api.models_records import HistoricalEventStats, RaceResult, ResultLink, TrackedEntity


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



__all__ = [
    "Base",
    "EnrollmentWindow",
    "Event",
    "EventSource",
    "HistoricalEventStats",
    "HttpCache",
    "JobTick",
    "RaceDistance",
    "RaceResult",
    "ResultLink",
    "ScrapeRun",
    "ScrapeRunError",
    "SyncJob",
    "TrackedEntity",
]
