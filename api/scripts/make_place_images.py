"""Build the photo of each municipality from Wikimedia Commons.

``place_photos.csv`` names the file that a person chose for each municipality. This script checks
its licence, cuts it to one size, and writes the photo with its credit. Run it from ``api/``:
``uv run python -m scripts.make_place_images``. A photo that is there is not fetched again.
"""

import csv
import json
import re
import sys
import time
from html import unescape
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import httpx
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_pascal

from sports_api.gazetteer import all_places
from sports_api.textutil import slugify

_COMMONS = "https://commons.wikimedia.org"
# A generic name. Commons asks clients to say what they are.
_AGENT = {"User-Agent": "place-images-script/1.0 (maintenance tool)"}
_LICENCE = re.compile(r"^(?:CC0(?: 1\.0)?|CC BY(?:-SA)? \d\.\d(?: [a-z]{2})?|Public domain)$")
_TAG = re.compile(r"<[^>]+>")
_CHOICES = Path(__file__).with_name("place_photos.csv")
_WEB = Path(__file__).resolve().parents[2] / "web"
_SIZE = (480, 320)
_BATCH = 40
_PAUSE_SECONDS = 2.0
_TRIES = 6
_LONGEST_AUTHOR = 120


class _Text(BaseModel):
    """One value of the metadata."""

    value: str = ""


class _Metadata(BaseModel):
    """The metadata that a credit needs."""

    model_config = ConfigDict(alias_generator=to_pascal)

    artist: _Text = _Text()
    license_short_name: _Text = _Text()
    license_url: _Text = _Text()


class _Image(BaseModel):
    """One version of a file."""

    thumburl: str
    extmetadata: _Metadata


class _Page(BaseModel):
    """A file of Commons."""

    title: str
    imageinfo: list[_Image] = []


class _Query(BaseModel):
    """The files of an answer."""

    pages: dict[str, _Page]


class _Answer(BaseModel):
    """The answer of the API of Commons."""

    query: _Query


def _get(client: httpx.Client, url: str, params: dict[str, str] | None = None) -> httpx.Response:
    """Fetch an address, and wait as long as the server asks."""
    for _ in range(_TRIES):
        answer = client.get(url, params=params)
        time.sleep(_PAUSE_SECONDS)
        if answer.status_code != httpx.codes.TOO_MANY_REQUESTS:
            return answer.raise_for_status()
        wait: str = answer.headers.get("Retry-After", "")
        time.sleep(int(wait) if wait.isdigit() else 60)
    sys.exit("Commons still limits this client. Run the script again later.")


def _files(client: httpx.Client, titles: list[str]) -> dict[str, _Image]:
    """Read the address and the licence of some files."""
    found: dict[str, _Image] = {}
    for start in range(0, len(titles), _BATCH):
        params = {
            "action": "query",
            "format": "json",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata",
            "iiurlwidth": "960",
            "titles": "|".join(f"File:{title}" for title in titles[start : start + _BATCH]),
        }
        answer = _Answer.model_validate_json(_get(client, f"{_COMMONS}/w/api.php", params).content)
        for page in answer.query.pages.values():
            if page.imageinfo:
                found[page.title.removeprefix("File:")] = page.imageinfo[0]
    return found


def _plain(markup: str) -> str:
    """Return the text of a value that can hold HTML."""
    return " ".join(unescape(_TAG.sub(" ", markup)).split())


def _credit(town: str, title: str, image: _Image) -> dict[str, str]:
    """Return the credit of a photo.

    Args:
        town: Municipality that the photo shows.
        title: Name of the file on Commons.
        image: Its address and metadata.

    Returns:
        The credit, as the web app reads it.

    Raises:
        ValueError: The licence does not allow this use, or the author is not named.
    """
    licence = image.extmetadata.license_short_name.value
    author = _plain(image.extmetadata.artist.value)[:_LONGEST_AUTHOR]
    if not _LICENCE.match(licence) or not author:
        raise ValueError(f"{town}: licence {licence!r}, author {author!r}")
    return {
        "municipality": town,
        "title": title.rsplit(".", 1)[0],
        "author": author,
        "licence": licence,
        "licence_url": image.extmetadata.license_url.value.replace("http://", "https://"),
        "source": f"{_COMMONS}/wiki/File:{quote(title.replace(' ', '_'))}",
    }


def _write_photo(content: bytes, target: Path) -> None:
    """Cut a photo to the size of the cards. The metadata of the camera is left out."""
    with Image.open(BytesIO(content)) as source:
        upright = ImageOps.exif_transpose(source).convert("RGB")
    photo = ImageOps.fit(upright, _SIZE, Image.Resampling.LANCZOS, centering=(0.5, 0.45))
    photo.save(target, "WEBP", quality=62, method=6)


def _choices(towns: set[str]) -> dict[str, str]:
    """Return the chosen file of each municipality."""
    with _CHOICES.open(encoding="utf-8", newline="") as lines:
        _heading, *rows = csv.reader(lines)
    chosen = {row[0]: row[1] for row in rows}
    if set(chosen) - towns:
        sys.exit(f"not in the gazetteer: {sorted(set(chosen) - towns)}")
    return chosen


def _collect(chosen: dict[str, str], folder: Path) -> list[dict[str, str]]:
    """Write the photos that are missing, and return the credit of every photo."""
    named: list[dict[str, str]] = []
    with httpx.Client(headers=_AGENT, timeout=60, follow_redirects=True) as client:
        files = _files(client, sorted(set(chosen.values())))
        for town, title in sorted(chosen.items()):
            named.append(_credit(town, title, files[title]))
            target = folder / f"{slugify(town)}.webp"
            if not target.exists():
                _write_photo(_get(client, files[title].thumburl).content, target)
    return named


def _write_list(name: str, content: list[str] | list[dict[str, str]]) -> None:
    """Write a list that the web app imports."""
    text = json.dumps(content, ensure_ascii=False, indent=2)
    (_WEB / "src" / "places" / f"{name}.json").write_text(f"{text}\n", encoding="utf-8")


def main() -> None:
    """Write the photos, the list of their names, and their credits."""
    towns = {place.name for place in all_places()}
    chosen = _choices(towns)
    folder = _WEB / "public" / "places"
    folder.mkdir(parents=True, exist_ok=True)
    named = _collect(chosen, folder)
    slugs = sorted(slugify(town) for town in chosen)
    for stray in set(folder.glob("*.webp")) - {folder / f"{slug}.webp" for slug in slugs}:
        stray.unlink()
    _write_list("photos", slugs)
    _write_list("credits", named)
    print(f"{len(named)} photos. Without one: {sorted(towns - set(chosen))}")


if __name__ == "__main__":
    main()
