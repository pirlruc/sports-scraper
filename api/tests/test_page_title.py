"""What the title of an event page says about the type of the race."""

import pytest

from sports_api.crawl_detail import merge_detail
from tests.crawlkit import listed


@pytest.mark.parametrize(
    ("stored", "title", "expected"),
    [
        ("road", "Volta a Alfa - Trail", ("trail", "trail")),
        ("road", "Portal dos trilhos", ("road", "road")),
        ("road", "Volta a Alfa", ("road", "road")),
        ("walk", "Volta a Alfa - Trail", ("walk", "walk")),
    ],
)
def test_the_page_title_only_replaces_the_default_type(
    stored: str, title: str, expected: tuple[str, str]
) -> None:
    """The title must carry the name of the race. The text of the page never counts."""
    entry, page = listed(0), listed(0)
    entry.name, page.name = "Volta a Alfa", title
    entry.event_type = entry.sub_discipline = stored
    page.event_type, page.description = "ocr", "Corrida de obstaculos na serra"
    merged = merge_detail(entry, page)
    assert (merged.event_type, merged.sub_discipline) == expected
