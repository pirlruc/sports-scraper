"""Fill what a kept event lacks from the duplicate that goes."""

from collections.abc import Iterable

from sports_api.models import EnrollmentWindow, Event, RaceDistance

_EVENT_BLANKS = (
    "official_url",
    "registration_url",
    "regulamento_url",
    "guia_do_atleta_url",
    "news_url",
    "results_url",
    "results_published_at",
    "photo_gallery_url",
    "organizer_name",
    "extracted_by_model",
    "start_time",
    "edition_number",
    "timing_provider",
    "has_chip_timing",
    "has_pacers",
    "bib_pickup_info",
    "start_place",
    "locality",
    "mandatory_gear_summary",
    "refund_transfer_policy",
)
_EVENT_FLAGS = (
    "is_youth",
    "has_bag_drop",
    "has_showers",
    "has_shuttle",
    "includes_post_race_meal",
    "includes_tshirt",
    "includes_medal",
)
_PLACE = ("municipality", "district", "region", "latitude", "longitude", "coords_precision")
_DISTANCE_BLANKS = (
    "sub_discipline",
    "elevation_gain_m",
    "elevation_loss_m",
    "max_altitude_m",
    "min_age",
    "start_datetime",
    "cutoff_minutes",
    "aid_stations_count",
    "gpx_url",
    "course_map_url",
    "itra_points",
    "utmb_index_category",
    "max_participants",
    "spots_remaining",
    "results_url",
    "results_published_at",
)


def _read(row: object, name: str) -> object:
    """Return a column."""
    value: object = getattr(row, name)
    return value


def _fill(kept: object, gone: object, fields: Iterable[str]) -> None:
    """Copy each field that the kept row leaves empty. Zero and False are answers."""
    for name in fields:
        if _read(kept, name) in (None, ""):
            setattr(kept, name, _read(gone, name))


def _either(kept: object, gone: object, flags: Iterable[str]) -> None:
    """Set each flag that one of the rows has."""
    for name in flags:
        if _read(gone, name) is True:
            setattr(kept, name, True)


def _known[ValueT](*values: ValueT | None) -> list[ValueT]:
    """Return the values that are set."""
    return [value for value in values if value is not None]


def fill_event(keep: Event, gone: Event) -> None:
    """Complete an event. Its own facts win, except that a cancelled race stays cancelled.

    Args:
        keep: Event that stays.
        gone: Event that goes.
    """
    _fill(keep, gone, _EVENT_BLANKS)
    _either(keep, gone, _EVENT_FLAGS)
    if not keep.municipality and gone.municipality:
        # The parts of a place belong together.
        for name in _PLACE:
            setattr(keep, name, _read(gone, name))
    keep.competitions = sorted({*keep.competitions, *gone.competitions})
    keep.circuits_and_certifications = sorted(
        {*keep.circuits_and_certifications, *gone.circuits_and_certifications}
    )
    keep.circuits = sorted({*keep.circuits, *gone.circuits})
    keep.organizer_social_urls = sorted({*keep.organizer_social_urls, *gone.organizer_social_urls})
    keep.search_text = " ".join(
        dict.fromkeys([*keep.search_text.split(), *gone.search_text.split()])
    )
    keep.price_min_cents = min(_known(keep.price_min_cents, gone.price_min_cents), default=None)
    keep.price_max_cents = max(_known(keep.price_max_cents, gone.price_max_cents), default=None)
    keep.last_seen_at = max(_known(keep.last_seen_at, gone.last_seen_at), default=None)
    if gone.status == "cancelled" or keep.status == "unconfirmed":
        keep.status = gone.status


def fill_distance(kept: RaceDistance, gone: RaceDistance) -> None:
    """Complete a distance.

    Args:
        kept: Distance that stays.
        gone: The same distance of the duplicate.
    """
    _fill(kept, gone, _DISTANCE_BLANKS)
    _either(kept, gone, ("is_youth", "is_active"))
    if kept.surface_type == "mixed":
        kept.surface_type = gone.surface_type


def fill_window(kept: EnrollmentWindow, gone: EnrollmentWindow) -> None:
    """Complete a phase.

    Args:
        kept: Phase that stays.
        gone: The same phase of the duplicate.
    """
    _fill(kept, gone, ("federated_price_cents", "insurance_cents"))
