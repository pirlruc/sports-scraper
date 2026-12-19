"""Edition number and series key, read from the name of a race."""

import re
import unicodedata

MAX_NAME = 300
_ROMAN = r"(?:xxx|(?=[ivx])x{0,2}(?:ix|iv|v?i{0,3}))"
_NUMBER = rf"(\d{{1,3}}|{_ROMAN})"
_MONTH = "janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro"
# "1ª Etapa" and "1º de Maio" number something other than the edition.
_NOT_EDITION = (
    r"(?!\s*(?:etapa|fase|dia|jornada|prova|manga|turno|aniversario|encontro|divis\w+|e\s+\d\w*)\b"
    rf"|\s*(?:de\s+)?(?:{_MONTH})\b)"
)
_BEFORE_WORD = re.compile(rf"(?<!\w){_NUMBER}\s*\.?\s*[ªº°ao]?\s*(?:edicao\b|ed\.)", re.IGNORECASE)
_AFTER_WORD = re.compile(
    rf"(?:\bedicao\b|\bed\.)\s*(?:n\.?\s*[ºo°]?\s*)?{_NUMBER}(?!\w)", re.IGNORECASE
)
_ORDINAL = re.compile(
    rf"(?<!\w){_NUMBER}(?:\s*\.?\s*[ªº°]|(?<=\d)[ao]\b){_NOT_EDITION}", re.IGNORECASE
)
_LEADING = re.compile(
    rf"(?:^|(?<=[|:(])\s*|(?<=\s[-–—]\s))({_ROMAN})(?=\s+[^\W\d_]){_NOT_EDITION}"
    r"(?!\s+(?:km|milhas|horas|leguas)\b)",
    re.IGNORECASE,
)
_PRONOUN = re.compile(r"\s+(?:love|run|am|can|feel)\b", re.IGNORECASE)
_YEAR = re.compile(r"\b(?:19|20)\d{2}(?:\s*/\s*(?:20)?\d{2})?\b")
_WORD = re.compile(r"\bedicao\b|\bed\.", re.IGNORECASE)
_SAINT = re.compile(r"\bsta\.(?=\s|$)", re.IGNORECASE)
_SAO = re.compile(r"\bs\.(?=\s|$)", re.IGNORECASE)
_ORDINAL_SIGN = re.compile(r"(\d)\s*\.?\s*[ªº°]")
_ARTICLE = re.compile(r"^d[aeo]s? ")
_PUNCTUATION = re.compile(r"[\W_]+")
_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10}


def edition_and_key(name: str) -> tuple[int | None, str]:
    """Split a race name into its edition and the part all editions share.

    The key groups editions. It is not an identity: a name such as ``Corrida de Natal``
    is used by several towns.

    Args:
        name: Display name, such as ``27.ª Corrida do Tejo 2026``.

    Returns:
        The edition, or None, and the key.
    """
    plain = _without_accents(name)
    found: list[int] = []
    text = plain
    for pattern in (_BEFORE_WORD, _AFTER_WORD, _ORDINAL, _LEADING):
        text = _take(pattern, text.strip(), found, leading=pattern is _LEADING)
    text = _WORD.sub(" ", _YEAR.sub(" ", text))
    # "XIII Edição dos Trilhos" leaves an article in front.
    return (found[0] if found else None), (_ARTICLE.sub("", _fold(text)) or _fold(plain))[:MAX_NAME]


def series_key(name: str) -> str:
    """Return the part of a name that its editions share.

    Args:
        name: Display name.

    Returns:
        The folded name without year and edition.
    """
    return edition_and_key(name)[1]


def _take(pattern: re.Pattern[str], text: str, found: list[int], *, leading: bool) -> str:
    """Cut the edition numbers a pattern finds and add them to the list."""
    kept: list[str] = []
    last = 0
    for match in pattern.finditer(text):
        raw = str(match.group(1))
        value = _value(raw)
        if value == 0 or (leading and not _is_leading_edition(raw, text, match.end())):
            continue
        found.append(value)
        kept.extend((text[last : match.start()], " "))
        last = match.end()
    return "".join((*kept, text[last:]))


def _is_leading_edition(raw: str, text: str, end: int) -> bool:
    """Tell ``V Corrida`` from a lowercase letter and from the English pronoun."""
    if len(raw) == 1 and not raw.isupper():
        return False
    return not (raw == "I" and _PRONOUN.match(text, end))


def _value(raw: str) -> int:
    """Read a decimal or Roman number."""
    if raw.isdigit():
        return int(raw)
    digits = [_ROMAN_VALUES[letter] for letter in raw.casefold()]
    following = [*digits[1:], 0]
    return sum(
        -digit if digit < after else digit for digit, after in zip(digits, following, strict=True)
    )


def _without_accents(text: str) -> str:
    """Drop accents and keep the case, which tells ``V`` from ``v``."""
    split = unicodedata.normalize("NFD", text)
    return " ".join("".join(c for c in split if unicodedata.category(c) != "Mn").split())


def _fold(text: str) -> str:
    """Expand saints, turn punctuation into spaces, and lower the case."""
    spelled = _SAO.sub("sao", _SAINT.sub("santa", text))
    spaced = _PUNCTUATION.sub(" ", _ORDINAL_SIGN.sub(r"\1 ", spelled))
    return " ".join(spaced.casefold().split())
