"""The seed of the migration round trip: its choices offline, and one run on the test database."""

import psycopg
import pytest
from scripts import migration_rows as rows


def test_a_check_that_lists_texts_gives_the_first_one() -> None:
    """The first allowed text of a column is kept, and other checks are ignored."""
    found = rows.allowed(
        [
            ("jobs", "CHECK ((status = ANY (ARRAY['queued'::text, 'done'::text])))"),
            ("jobs", "CHECK ((status = ANY (ARRAY['late'::text])))"),
            ("events", "CHECK (((kind)::text = ANY ((ARRAY['road'::character varying])::text[])))"),
            ("votes", "CHECK (((value >= 0) AND (value <= 2)))"),
        ]
    )
    assert found == {("jobs", "status"): "queued", ("events", "kind"): "road"}


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("int4", 1),
        ("bool", False),
        ("float8", 1.0),
        ("_text", []),
        ("text", "t.c"),
        ("citext", "t.c"),
    ],
)
def test_a_value_fits_the_type(kind: str, expected: object) -> None:
    """Each type gets a value that the database accepts."""
    assert rows.plain(rows.Column("t", "c", kind, True)) == expected


def test_a_text_fits_the_length_of_its_column() -> None:
    """A varchar column gets the end of the name, so it is never too long."""
    assert rows.plain(rows.Column("t", "c", "varchar", True, 2)) == ".c"


def test_a_variant_gives_another_value() -> None:
    """The second row of a parent differs from the first in every key."""
    column = rows.Column("t", "c", "uuid", True)
    assert rows.plain(column, rows.TWIN) != rows.plain(column)
    assert rows.plain(rows.Column("t", "c", "text", True), rows.TWIN) == "t.c#2"


def test_a_uuid_is_the_same_on_every_run() -> None:
    """The seed has no randomness, so two runs write the same rows."""
    column = rows.Column("t", "c", "uuid", True)
    assert rows.plain(column) == rows.plain(column)
    assert rows.plain(column) != rows.plain(rows.Column("t", "d", "uuid", True))


def test_an_optional_column_stays_empty() -> None:
    """Only a column that needs a value, or that a constraint needs, is filled."""
    column = rows.Column("t", "c", "text", False)
    assert rows.choose(column, None, {}, {}) is rows.EMPTY
    assert "c" not in rows.fill("t", [column], {}, {}, {})


def test_a_foreign_key_takes_the_value_of_the_parent() -> None:
    """A child row points to the row that was written first."""
    column = rows.Column("child", "parent_id", "uuid", True)
    assert rows.choose(column, ("parent", "id"), {("parent", "id"): "p"}, {}) == "p"


def test_a_check_beats_the_type() -> None:
    """A listed text comes from the check."""
    status = rows.Column("jobs", "status", "text", True)
    assert rows.choose(status, None, {}, {("jobs", "status"): "queued"}) == "queued"


def test_a_command_is_needed(capsys: pytest.CaptureFixture[str]) -> None:
    """A missing or unknown command prints the usage and fails."""
    assert rows.main([]) == 2
    assert rows.main(["drop"]) == 2
    assert "usage" in capsys.readouterr().err


@pytest.mark.usefixtures("session")
def test_every_table_gets_a_row_and_no_check_refuses_it() -> None:
    """The seed fits the schema of this tree, so a new constraint cannot break it unseen."""
    with psycopg.connect(rows.address()) as connection:
        rows.seed(connection)
        found = rows.counts(connection)
        connection.rollback()
    assert found
    assert found.pop("events") == 2  # merge_dismissals names two events
    assert set(found.values()) == {1}
