"""Bookkeeping of search discovery."""

from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models import Base


class SearchExamined(Base):
    """A page that was read and turned down, kept as a digest until it expires.

    The row has no address, query, or verdict, so it is not a copy of a search result.
    """

    __tablename__ = "search_examined"

    url_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
