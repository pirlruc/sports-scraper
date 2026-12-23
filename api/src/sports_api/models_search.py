"""Bookkeeping of search discovery and of the model budget."""

import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models import Base


class SearchExamined(Base):
    """A page that was read and turned down, kept as a digest until it expires.

    The row has no address, query, or verdict, so it is not a copy of a search result.
    """

    __tablename__ = "search_examined"
    __table_args__ = (Index("ix_search_examined_expires_at", "expires_at"),)

    url_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LlmUsage(Base):
    """How many model calls were made on one UTC day."""

    __tablename__ = "llm_usage"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer)
    # The public pre-fill spends this one, so it cannot use up the budget of the operator.
    prefill_calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class SearchQuery(Base):
    """One query sent to a search API. It is the budget and the rotation, not a result."""

    __tablename__ = "search_queries"
    __table_args__ = (Index("ix_search_queries_day", "day"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    day: Mapped[date] = mapped_column(Date, index=True)
    provider: Mapped[str] = mapped_column(String(20))
    query_text: Mapped[str] = mapped_column(String(200))
    results_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fresh_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
