"""Move stored island events to the official point of their municipality.

Revision ID: b7c9e4f16a52
Revises: a2b8d3e05f41
Create Date: 2026-12-19 18:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b7c9e4f16a52"
down_revision: str | None = "a2b8d3e05f41"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# CAOP 2025, centroid of the largest polygon. The earlier points had three decimals.
_POINTS = (
    ("Angra do Heroísmo", "Ilha Terceira", 38.70823, -27.24881),
    ("Calheta (Açores)", "Ilha de São Jorge", 38.59423, -27.91416),
    ("Calheta (Madeira)", "Ilha da Madeira", 32.77028, -17.18232),
    ("Câmara de Lobos", "Ilha da Madeira", 32.70228, -16.97668),
    ("Corvo", "Ilha do Corvo", 39.69992, -31.10585),
    ("Funchal", "Ilha da Madeira", 32.67884, -16.91958),
    ("Horta", "Ilha do Faial", 38.57812, -28.70024),
    ("Lagoa (Açores)", "Ilha de São Miguel", 37.74587, -25.53584),
    ("Lajes das Flores", "Ilha das Flores", 39.41365, -31.21419),
    ("Lajes do Pico", "Ilha do Pico", 38.43001, -28.22388),
    ("Machico", "Ilha da Madeira", 32.74091, -16.80354),
    ("Madalena", "Ilha do Pico", 38.48577, -28.46260),
    ("Nordeste", "Ilha de São Miguel", 37.82355, -25.21690),
    ("Ponta Delgada", "Ilha de São Miguel", 37.81938, -25.72866),
    ("Ponta do Sol", "Ilha da Madeira", 32.72275, -17.09392),
    ("Porto Moniz", "Ilha da Madeira", 32.81700, -17.14671),
    ("Porto Santo", "Ilha do Porto Santo", 33.06873, -16.34256),
    ("Povoação", "Ilha de São Miguel", 37.76597, -25.26019),
    ("Praia da Vitória", "Ilha Terceira", 38.74686, -27.15528),
    ("Ribeira Brava", "Ilha da Madeira", 32.70898, -17.03246),
    ("Ribeira Grande", "Ilha de São Miguel", 37.80433, -25.45499),
    ("Santa Cruz", "Ilha da Madeira", 32.68984, -16.83541),
    ("Santa Cruz da Graciosa", "Ilha Graciosa", 39.05220, -28.01020),
    ("Santa Cruz das Flores", "Ilha das Flores", 39.47149, -31.19216),
    ("Santana", "Ilha da Madeira", 32.78128, -16.90513),
    ("São Roque do Pico", "Ilha do Pico", 38.49538, -28.31629),
    ("São Vicente", "Ilha da Madeira", 32.78707, -17.01094),
    ("Velas", "Ilha de São Jorge", 38.68326, -28.15046),
    ("Vila do Porto", "Ilha de Santa Maria", 36.97227, -25.09936),
    ("Vila Franca do Campo", "Ilha de São Miguel", 37.74458, -25.41773),
)


def upgrade() -> None:
    """Move events placed by municipality. Exact points of a source stay."""
    move = sa.text(
        "UPDATE events SET latitude = :latitude, longitude = :longitude, updated_at = now() "
        "WHERE municipality = :name AND district = :district "
        "AND coords_precision = 'municipality' "
        "AND (latitude, longitude) IS DISTINCT FROM (:latitude, :longitude)"
    )
    rows = [
        {"name": name, "district": district, "latitude": latitude, "longitude": longitude}
        for name, district, latitude, longitude in _POINTS
    ]
    op.get_bind().execute(move, rows)


def downgrade() -> None:
    """Keep the better points. The earlier ones were wrong."""
