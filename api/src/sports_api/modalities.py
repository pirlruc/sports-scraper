"""Modality, sub-discipline, and youth race classification."""

from sports_api.textutil import normalize_name

_YOUTH_TERMS = (
    "kids",
    "infantil",
    "infantis",
    "benjamim",
    "benjamins",
    "iniciado",
    "iniciados",
    "juvenil",
    "juvenis",
    "junior",
    "juniores",
    "sub-14",
    "sub-16",
    "sub-18",
    "sub-20",
    "jovem",
    "jovens",
    "criancas",
)

_RULES: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("vertical km", "kilometro vertical", "km vertical"), "trail", "vertical_km"),
    (("skyrunning", "sky marathon", "skymarathon", "sky race", "skyrace"), "trail", "skyrunning"),
    (
        ("ultra trail", "ultra-trail", "ultratrail", "100k", "100m", "100 milhas"),
        "trail",
        "ultra_trail",
    ),
    (("ocr", "obstaculos", "spartan", "brutal"), "ocr", "ocr"),
    (
        ("corta-mato", "corta mato", "cross country", "cross-country"),
        "cross_country",
        "cross_country",
    ),
    (("pista", "track", "estadio", "5000m", "10000m"), "track", "track"),
    (("caminhada", "walk", "marcha", "pedestre"), "walk", "walk"),
    (("trail", "serra", "montanha", "miut", "trilho"), "trail", "trail"),
)


def classify_event(
    name: str,
    description: str = "",
    sport_hint: str = "",
    distance_km: float | None = None,
) -> tuple[str, str, bool]:
    """Classify an event into ``(event_type, sub_discipline, is_youth)``.

    Args:
        name: Event name.
        description: Optional event description.
        sport_hint: Optional structured sport hint (e.g. JSON-LD ``sport``).
        distance_km: Optional representative distance in kilometres.

    Returns:
        Tuple of ``(event_type, sub_discipline, is_youth)``.
    """
    folded = normalize_name(f"{name} {sport_hint} {description}")
    is_youth = any(term in folded for term in _YOUTH_TERMS)
    for keywords, event_type, sub in _RULES:
        if any(word in folded for word in keywords):
            if sub == "trail" and distance_km is not None and distance_km >= 42.0:
                return "trail", "ultra_trail", is_youth
            return event_type, sub, is_youth
    return "road", "road", is_youth


def classify_distance(name: str, distance_km: float, event_sub: str) -> str:
    """Classify a single distance's ``sub_discipline``.

    Args:
        name: Distance name.
        distance_km: Distance in kilometres.
        event_sub: Parent event sub-discipline fallback.

    Returns:
        Distance sub-discipline string.
    """
    event_type, sub, _ = classify_event(name, distance_km=distance_km)
    if sub != "road":
        return sub
    if event_type == "road" and "estrada" in normalize_name(name):
        return "road"
    return event_sub or "road"
