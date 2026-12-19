"""JSON-LD event documents."""

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class _Ignore(BaseModel):
    """JSON object that drops unknown keys."""

    model_config = ConfigDict(extra="ignore")


class GeoLd(_Ignore):
    """JSON-LD geo coordinates."""

    latitude: str | float | None = None
    longitude: str | float | None = None


class AddressLd(_Ignore):
    """JSON-LD postal address."""

    addressLocality: str = ""
    addressRegion: str = ""


class PlaceLd(_Ignore):
    """JSON-LD place."""

    name: str = ""
    address: AddressLd | None = None
    geo: GeoLd | None = None


class SportsEventLd(_Ignore):
    """JSON-LD Event or SportsEvent.

    Extra keys are ignored. ``organizer`` is left out because sites type it as a
    person.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    type_name: str = Field(default="", alias="@type")
    external_id: str = Field(default="", alias="@id")
    name: str = ""
    startDate: str = ""
    endDate: str = ""
    sport: str = ""
    url: str = ""
    description: str = ""
    location: PlaceLd | None = None


_LD = TypeAdapter(SportsEventLd | list[SportsEventLd])
