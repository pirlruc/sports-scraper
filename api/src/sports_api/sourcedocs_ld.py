"""JSON-LD event documents."""

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, TypeAdapter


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


def _as_list(value: object) -> object:
    """JSON-LD writes one type as text and several as a list."""
    return [value] if isinstance(value, str) else value


class GraphLd(_Ignore):
    """JSON-LD document that keeps its nodes under ``@graph``."""

    nodes: list[object] = Field(default=[], alias="@graph")


class SportsEventLd(_Ignore):
    """JSON-LD Event or SportsEvent.

    Extra keys are ignored. ``organizer`` is left out because sites type it as a
    person.
    """

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    type_names: Annotated[list[str], BeforeValidator(_as_list)] = Field(default=[], alias="@type")
    external_id: str = Field(default="", alias="@id")
    name: str = ""
    startDate: str = ""
    endDate: str = ""
    sport: str = ""
    url: str = ""
    description: str = ""
    location: PlaceLd | None = None


class OfferLd(_Ignore):
    """JSON-LD offer. Its price is not read, because sites leave out the phases."""

    name: str = ""
    url: str = ""


class OffersLd(_Ignore):
    """The offers of a JSON-LD event."""

    offers: list[OfferLd] = []


LD_DOCUMENT: TypeAdapter[list[object] | dict[str, object]] = TypeAdapter(
    list[object] | dict[str, object]
)
