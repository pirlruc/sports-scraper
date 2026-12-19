"""Typed HTTP responses for race series."""

from pydantic import BaseModel


class SeriesOut(BaseModel):
    """Editions that share a name. Towns can share one too, so check the municipalities."""

    series_key: str
    name: str
    editions: int
    first_year: int
    last_year: int
    municipalities: list[str]
    latest_event_id: str
    latest_slug: str
    latest_start_date: str


class SeriesPageOut(BaseModel):
    """A keyset page of series."""

    items: list[SeriesOut]
    next_cursor: str | None = None
    total: int
