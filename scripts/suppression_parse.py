# Vendored from pirlruc/commondevops@v6.33.0 (f7932e71ccde0323e83423dc58a2633d8d1a6341).
"""YAML deviation and threshold parsing for suppression checks."""

from __future__ import annotations

import re
from pathlib import Path

_ENTRY_ID = re.compile(r"^\s*- id:\s*(\S+)\s*$")
_ENTRY_FIELD = re.compile(r"^\s+(epic|approved_by|review|key|repo_value):\s*(.+?)\s*$")
_GATE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$")
_THRESHOLD = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(-?\d+(?:\.\d+)?)\s*(?:#.*)?$")
# Used only while scanning profile.thresholds.yml on disk. A tracked path in
# the diff is always scanned, including one under build/.
_SKIP_PARTS = {".git", ".venv", "node_modules", "build", "build-host"}


def parse_deviations(text: str) -> list[dict[str, str]]:
    """Parse the flat deviation entries this check needs."""
    entries: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in text.splitlines():
        matched = _ENTRY_ID.match(line)
        if matched:
            current = {"id": matched.group(1)}
            entries.append(current)
            continue
        if current is None:
            continue
        field = _ENTRY_FIELD.match(line)
        if field:
            current[field.group(1)] = field.group(2).strip("'\"")
    return entries


def parse_thresholds(text: str) -> dict[str, float]:
    """Read top-level numeric keys. Nested blocks are ignored."""
    values: dict[str, float] = {}
    for line in text.splitlines():
        matched = _THRESHOLD.match(line)
        if matched:
            values[matched.group(1)] = float(matched.group(2))
    return values


def parse_gates(text: str) -> dict[str, tuple[str, ...]]:
    """Read every top-level key as a tuple of scalars.

    A flow list, a block list, and a comma-separated string give one item each.
    """
    gates: dict[str, tuple[str, ...]] = {}
    key = ""
    for raw in text.splitlines():
        line = re.sub(r"(^|\s)#.*$", "", raw).rstrip()
        matched = _GATE.match(line)
        if matched:
            key = matched.group(1)
            parts = matched.group(2).strip("[]").split(",")
        elif key and line.lstrip().startswith("- "):
            parts = [*gates[key], line.lstrip()[2:]]
        else:
            continue
        gates[key] = tuple(item for part in parts if (item := part.strip(" '\"")))
    return gates


def lint_window_days(root: Path) -> int:
    """Smallest ``lint_exception_max_days`` in the tree, or 14."""
    found: list[int] = []
    for path in root.rglob("*profile.thresholds.yml"):
        if _SKIP_PARTS.intersection(path.parts):
            continue
        values = parse_thresholds(path.read_text(encoding="utf-8"))
        if "lint_exception_max_days" in values:
            found.append(int(values["lint_exception_max_days"]))
    return min(found) if found else 14
