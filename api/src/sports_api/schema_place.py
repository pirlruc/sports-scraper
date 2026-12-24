"""Where a race happens, as every answer says it."""

from pydantic import BaseModel

from sports_api.vocab import RegionCode


class RacePlaceOut(BaseModel):
    """Where a race happens."""

    region: RegionCode
    district: str
    municipality: str
    locality: str = ""
    latitude: float | None = None
    longitude: float | None = None
    coords_precision: str = "none"
