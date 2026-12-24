"""A Minha Corrida, a calendar published as one JSON list (Tier 1B)."""

import re
from datetime import date
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from sports_api.adapters_dates import parse_pt_date, region_from_text
from sports_api.adapters_html import detail_from_html, make_event_draft
from sports_api.adapters_lines import NamedLength, named_length, parse_clock_time
from sports_api.adapters_races import race_start, to_distance
from sports_api.adapters_tier1b import GatedTier1BAdapter
from sports_api.adapters_types import DistanceDraft, EventDraft
from sports_api.circuits import settle_circuits
from sports_api.httpclient import FetchResult
from sports_api.modalities import classify_event, is_other_sport
from sports_api.textutil import normalize_name, slugify
from sports_api.urls import safe_http_url

_SITE = "https://aminhacorrida.pt"
# The type of the list, and the word that tells it to the classifier.
_HINTS = {
    "trail": "trail",
    "road": "corrida",
    "walk": "caminhada",
    "kids": "corrida",
    "colectividades": "corrida",
}
_FIXED_KM = {"maratona": 42.195, "meia maratona": 21.0975}
_ORDINAL = re.compile(r"^\d+\.?[ºª]\s*")


# The list writes an unknown text as null.
_Text = Annotated[str, BeforeValidator(lambda value: value or "")]


class _Race(BaseModel):
    """One race of the list."""

    model_config = ConfigDict(extra="ignore")

    name: str
    date: str
    location: _Text = ""
    district: _Text = ""
    municipality: _Text = ""
    race_type: _Text = ""
    distances: list[str] = []
    website: _Text = ""
    description: _Text = ""
    start_time: _Text = ""
    is_international: bool | None = None


class _RaceList(BaseModel):
    """The answer of the list. A race that does not fit is left out alone."""

    model_config = ConfigDict(extra="ignore")

    events: list[object] = Field(default=[])


class AMinhaCorridaAdapter(GatedTier1BAdapter):
    """A Minha Corrida, whose calendar page loads this list.

    Checked 2026-12-24: robots.txt allows it. The page of a race says nothing more, so
    only the list is read.
    """

    source_id = "aminhacorrida"
    entry_urls = (f"{_SITE}/api/races",)
    has_pages = False

    def count_cards(self, page: FetchResult) -> int:
        """Count the races in Portugal.

        Args:
            page: Fetched list.

        Returns:
            The number of races, other sports included.
        """
        return len(_races(page.body))

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Parse the list.

        Args:
            page: Fetched list.

        Returns:
            Draft events. Other sports are left out.
        """
        self.require_enabled()
        drafts = (_draft(race, self.source_id) for race in _races(page.body))
        return [draft for draft in drafts if draft is not None]

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Parse the page of one race, which an operator can refresh.

        Args:
            page: Fetched event page.

        Returns:
            The draft, or None when the page is not an event.
        """
        self.require_enabled()
        return detail_from_html(page, self.source_id)


def _races(body: bytes) -> list[_Race]:
    """Read the races in Portugal. A page that is not the list has none."""
    try:
        entries = _RaceList.model_validate_json(body).events
    except ValidationError:
        return []
    races: list[_Race] = []
    for entry in entries:
        try:
            races.append(_Race.model_validate(entry))
        except ValidationError:
            continue
    return [race for race in races if not race.is_international]


def _hint(race: _Race) -> str:
    """Return the word for the type. Among the obstacle races are gym contests."""
    if race.race_type == "ocr":
        return "ocr" if classify_event(race.name)[0] == "ocr" else ""
    return _HINTS.get(race.race_type, "")


def _draft(race: _Race, source_id: str) -> EventDraft | None:
    """Build one draft. None without a name or a day, and for another sport."""
    name, day, hint = " ".join(race.name.split()), parse_pt_date(race.date), _hint(race)
    if not name or day is None or not hint or is_other_sport(name):
        return None
    url = f"{_SITE}/prova/{slugify(name)}-{day.isoformat()}/"
    draft = make_event_draft(source_id, url, url, name, day, hint, municipality=_place(race))
    draft.region = region_from_text(f"{draft.municipality} {race.district}")
    draft.official_url = safe_http_url(race.website) or url
    draft.circuits = _circuits(race.description)
    draft.distances = _distances(race, day, draft.sub_discipline)
    return draft


def _place(race: _Race) -> str:
    """Return the place, with the municipality when the text lacks it."""
    known = normalize_name(race.municipality) in normalize_name(race.location)
    return race.location if known else f"{race.location}, {race.municipality}"


def _circuits(description: str) -> list[str]:
    """Read the circuit in ``34º Troféu de Atletismo de Cascais 2026/2027 · ...``."""
    return settle_circuits([_ORDINAL.sub("", part.strip()) for part in description.split("·")])


def _distances(race: _Race, day: date, sub: str) -> list[DistanceDraft]:
    """Read the lengths. The list repeats one length for all the races of the clubs."""
    if race.race_type == "colectividades":
        return []
    items = [_length(text) for text in race.distances]
    found = [to_distance(item, sub) for item in items if item is not None]
    clock = parse_clock_time(race.start_time)
    if clock is not None and len(found) == len(race.distances) == 1:
        found[0].start_datetime = race_start(day, clock)
    return found


def _length(text: str) -> NamedLength | None:
    """Read ``Trail 12km``, ``8 km (caminhada)``, or ``Meia Maratona``."""
    plain = " ".join(re.sub(r"[()]", " ", text).split())
    known = _FIXED_KM.get(normalize_name(plain))
    return named_length(plain, metres=True) if known is None else NamedLength(plain, known)
