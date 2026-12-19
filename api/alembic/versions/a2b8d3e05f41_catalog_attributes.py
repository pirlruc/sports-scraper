"""Competition, edition, timing, and age fields, with stronger series keys.

Revision ID: a2b8d3e05f41
Revises: f1a7c2d94e30
Create Date: 2026-12-19 18:00:00.000000

The name parsers below are frozen copies. A later change to the application must not
change what this revision writes.
"""

import re
import unicodedata
import uuid
from collections.abc import Callable, Sequence

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations
from sqlalchemy.dialects import postgresql

revision: str = "a2b8d3e05f41"
down_revision: str | None = "f1a7c2d94e30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_BATCH = 1000
_YOUTH = (
    "kids|infantil|infantis|benjami[mn]|iniciado|juvenil|juvenis|junior|sub-1[468]|sub-20"
    "|jovem|jovens|criancas"
)
_ROMAN = r"(?:xxx|(?=[ivx])x{0,2}(?:ix|iv|v?i{0,3}))"
_NUMBER = rf"(\d{{1,3}}|{_ROMAN})"
_MONTH = "janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
_NOT_EDITION = (
    r"(?!\s*(?:etapa|fase|dia|jornada|prova|manga|turno|aniversario|encontro|divis\w+|e\s+\d\w*)\b"
    rf"|\s*(?:de\s+)?(?:{_MONTH})\b)"
)
_LEADING = re.compile(
    rf"(?:^|(?<=[|:(])\s*|(?<=\s[-–—]\s))({_ROMAN})(?=\s+[^\W\d_]){_NOT_EDITION}"
    r"(?!\s+(?:km|milhas|horas|leguas)\b)",
    re.I,
)
_PATTERNS = (
    re.compile(rf"(?<!\w){_NUMBER}\s*\.?\s*[ªº°ao]?\s*(?:edicao\b|ed\.)", re.I),
    re.compile(rf"(?:\bedicao\b|\bed\.)\s*(?:n\.?\s*[ºo°]?\s*)?{_NUMBER}(?!\w)", re.I),
    re.compile(rf"(?<!\w){_NUMBER}(?:\s*\.?\s*[ªº°]|(?<=\d)[ao]\b){_NOT_EDITION}", re.I),
    _LEADING,
)
_PRONOUN = re.compile(r"\s+(?:love|run|am|can|feel)\b", re.I)
_OLD_SAINTS = re.compile(r"\bsta\.(?=\s|$)|\bs\.(?=\s|$)")


def _ops() -> Operations:
    """Return typed Alembic Operations bound to the active migration context."""
    return Operations(op.get_context())


def _plain(text: str) -> str:
    split = unicodedata.normalize("NFD", text)
    return " ".join("".join(c for c in split if unicodedata.category(c) != "Mn").split())


def _value(raw: str) -> int:
    if raw.isdigit():
        return int(raw)
    digits = [{"i": 1, "v": 5, "x": 10}[letter] for letter in raw.casefold()]
    after = [*digits[1:], 0]
    return sum(-a if a < b else a for a, b in zip(digits, after, strict=True))


def _is_edition(raw: str, text: str, end: int) -> bool:
    if len(raw) == 1 and not raw.isupper():
        return False
    return not (raw == "I" and _PRONOUN.match(text, end))


def _fold(text: str) -> str:
    text = re.sub(r"\bsta\.(?=\s|$)", "santa", text, flags=re.I)
    text = re.sub(r"\bs\.(?=\s|$)", "sao", text, flags=re.I)
    text = re.sub(r"(\d)\s*\.?\s*[ªº°]", r"\1 ", text)
    return " ".join(re.sub(r"[\W_]+", " ", text).casefold().split())


def _new_key(name: str) -> tuple[int | None, str]:
    plain = _plain(name)
    text = plain
    found: list[int] = []
    for pattern in _PATTERNS:
        text = text.strip()
        kept: list[str] = []
        last = 0
        for match in pattern.finditer(text):
            raw = str(match.group(1))
            value = _value(raw)
            if value == 0 or (pattern is _LEADING and not _is_edition(raw, text, match.end())):
                continue
            found.append(value)
            kept.extend((text[last : match.start()], " "))
            last = match.end()
        text = "".join((*kept, text[last:]))
    text = re.sub(r"\b(?:19|20)\d{2}(?:\s*/\s*(?:20)?\d{2})?\b", " ", text)
    text = re.sub(r"\bedicao\b|\bed\.", " ", text, flags=re.I)
    return (found[0] if found else None), (re.sub(r"^d[aeo]s? ", "", _fold(text)) or _fold(plain))[
        :300
    ]


def _old_key(name: str) -> tuple[int | None, str]:
    folded = _plain(name).casefold()
    folded = _OLD_SAINTS.sub(lambda m: "santa" if m.group() == "sta." else "sao", folded)
    folded = re.sub(r"\b(?:19|20)\d{2}\b", " ", folded)
    return None, " ".join(re.sub(r"\b\d+[aªº]\b", " ", folded).split())[:300]


def _rewrite_keys(parse: Callable[[str], tuple[int | None, str]], *, with_edition: bool) -> None:
    """Recompute the keys in id order, and touch only the rows that change."""
    bind = op.get_bind()
    ident: sa.ColumnClause[uuid.UUID] = sa.column("id", postgresql.UUID(as_uuid=True))
    name: sa.ColumnClause[str] = sa.column("name", sa.String())
    key: sa.ColumnClause[str] = sa.column("series_key", sa.String())
    edition: sa.ColumnClause[int] = sa.column("edition_number", sa.Integer())
    updated = sa.column("updated_at", sa.DateTime(timezone=True))
    events = sa.table("events", ident, name, key, edition, updated)
    last = uuid.UUID(int=0)
    while True:
        batch = sa.select(ident, name, key).where(ident > last).order_by(ident).limit(_BATCH)
        rows = bind.execute(batch).tuples().all()
        if not rows:
            return
        for event_id, label, stored in rows:
            number, fresh = parse(label)
            if fresh == stored and number is None:
                continue
            change = sa.update(events).where(ident == event_id)
            bind.execute(change.values({key: fresh, updated: sa.func.now()}))
            if with_edition:
                bind.execute(change.values({edition: number}))
        last = rows[-1][0]


def upgrade() -> None:
    """Add the fields, then fill what the stored names already say."""
    runner = _ops()
    for column in (
        sa.Column("competitions", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("edition_number", sa.Integer(), nullable=True),
        sa.Column("timing_provider", sa.String(40), nullable=False, server_default=""),
        sa.Column("has_chip_timing", sa.Boolean(), nullable=True),
        sa.Column("has_pacers", sa.Boolean(), nullable=True),
    ):
        runner.add_column("events", column)
    runner.add_column(
        "race_distances",
        sa.Column("is_youth", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    runner.add_column("race_distances", sa.Column("min_age", sa.Integer(), nullable=True))
    runner.create_check_constraint("events_edition", "events", "edition_number BETWEEN 1 AND 999")
    runner.create_check_constraint(
        "distances_min_age", "race_distances", "min_age BETWEEN 0 AND 99"
    )
    _rewrite_keys(_new_key, with_edition=True)
    youth = sa.text(
        "WITH marked AS (UPDATE race_distances d SET is_youth = true FROM events e "
        "WHERE e.id = d.event_id AND (d.normalized_name ~ :terms OR e.normalized_name ~ :terms) "
        "RETURNING d.event_id) "
        "UPDATE events SET updated_at = now() WHERE id IN (SELECT event_id FROM marked)"
    )
    op.get_bind().execute(youth, {"terms": _YOUTH})


def downgrade() -> None:
    """Restore the older keys and drop the fields."""
    runner = _ops()
    _rewrite_keys(_old_key, with_edition=False)
    runner.drop_constraint("distances_min_age", "race_distances", type_="check")
    runner.drop_constraint("events_edition", "events", type_="check")
    for name in ("min_age", "is_youth"):
        runner.drop_column("race_distances", name)
    for name in (
        "has_pacers",
        "has_chip_timing",
        "timing_provider",
        "edition_number",
        "competitions",
    ):
        runner.drop_column("events", name)
