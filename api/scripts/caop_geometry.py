"""Read map polygons and turn their centroids into latitude and longitude."""

import math
from array import array
from dataclasses import dataclass

type Ring = list[tuple[float, float]]


@dataclass(frozen=True)
class Grid:
    """A transverse Mercator grid on the GRS80 ellipsoid."""

    meridian: float
    scale: float = 0.9996
    false_easting: float = 500_000.0
    parallel: float = 0.0


# EPSG codes of the files: mainland, western and eastern Azores, and Madeira.
GRIDS = {
    3763: Grid(-(8 + 7 / 60 + 59.19 / 3600), 1.0, 0.0, 39 + 40 / 60 + 5.73 / 3600),
    5014: Grid(-33.0),
    5015: Grid(-27.0),
    5016: Grid(-15.0),
}


class Wkb:
    """Read the polygons of a GeoPackage geometry."""

    def __init__(self, blob: bytes) -> None:
        """Skip the GeoPackage header.

        Args:
            blob: Value of the geometry column.
        """
        envelope = (blob[3] >> 1) & 7
        self.blob = blob
        self.offset = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[envelope]

    def _count(self) -> int:
        """Read an unsigned integer."""
        start = self.offset
        self.offset += 4
        return int.from_bytes(self.blob[start : self.offset], "little")

    def _ring(self, width: int) -> Ring:
        """Read one ring and keep its first two ordinates."""
        size = self._count() * width * 8
        values = array("d")
        values.frombytes(self.blob[self.offset : self.offset + size])
        self.offset += size
        return list(zip(values[0::width], values[1::width], strict=True))

    def polygons(self) -> list[Ring]:
        """Read every polygon.

        Returns:
            The outer ring of each polygon.

        Raises:
            ValueError: The geometry is big-endian or not a polygon.
        """
        if self.blob[self.offset] != 1:
            raise ValueError("expected little-endian geometry")
        self.offset += 1
        kind = self._count()
        base, width = kind % 1000, 2 + {0: 0, 1: 1, 2: 1, 3: 2}[kind // 1000]
        if base == 6:
            return [ring for _ in range(self._count()) for ring in self.polygons()]
        if base != 3:
            raise ValueError(f"unexpected geometry type {kind}")
        rings = [self._ring(width) for _ in range(self._count())]
        return rings[:1]


def centroid(ring: Ring) -> tuple[float, float, float]:
    """Return the area of a ring and its centroid.

    Args:
        ring: Closed ring of grid positions.

    Returns:
        Area, easting, and northing.
    """
    x0, y0 = ring[0]
    area = east = north = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
        cross = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        area += cross
        east += (x1 + x2 - 2 * x0) * cross
        north += (y1 + y2 - 2 * y0) * cross
    return abs(area) / 2, x0 + east / (3 * area), y0 + north / (3 * area)


def to_degrees(grid: Grid, east: float, north: float) -> tuple[float, float]:
    """Convert a grid position to latitude and longitude with Krüger's series.

    Args:
        grid: Grid of the position.
        east: Easting in metres.
        north: Northing in metres.

    Returns:
        Latitude and longitude in degrees.
    """
    flat = 1 / 298.257222101
    n = flat / (2 - flat)
    radius = 6_378_137 / (1 + n) * (1 + n**2 / 4 + n**4 / 64)
    eccentricity = math.sqrt(flat * (2 - flat))
    origin = math.radians(grid.parallel)
    chi = math.atanh(math.sin(origin)) - eccentricity * math.atanh(eccentricity * math.sin(origin))
    xi0 = math.atan(math.sinh(chi))
    alpha = (n / 2 - 2 * n**2 / 3 + 5 * n**3 / 16, 13 * n**2 / 48 - 3 * n**3 / 5, 61 * n**3 / 240)
    beta = (n / 2 - 2 * n**2 / 3 + 37 * n**3 / 96, n**2 / 48 + n**3 / 15, 17 * n**3 / 480)
    delta = (2 * n - 2 * n**2 / 3 - 2 * n**3, 7 * n**2 / 3 - 8 * n**3 / 5, 56 * n**3 / 15)
    start = radius * (xi0 + sum(a * math.sin(2 * j * xi0) for j, a in enumerate(alpha, 1)))
    xi = (north / grid.scale + start) / radius
    eta = (east - grid.false_easting) / (grid.scale * radius)
    xi1 = xi - sum(b * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, b in enumerate(beta, 1))
    eta1 = eta - sum(
        b * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, b in enumerate(beta, 1)
    )
    conformal = math.asin(math.sin(xi1) / math.cosh(eta1))
    latitude = conformal + sum(d * math.sin(2 * j * conformal) for j, d in enumerate(delta, 1))
    longitude = grid.meridian + math.degrees(math.atan2(math.sinh(eta1), math.cos(xi1)))
    return math.degrees(latitude), longitude
