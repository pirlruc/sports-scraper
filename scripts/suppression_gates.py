# Vendored from pirlruc/commondevops@v6.33.0 (f7932e71ccde0323e83423dc58a2633d8d1a6341).
"""Threshold lowering, deviation gap, and assertion advisory checks.

Evaluates changed threshold files, guardrail deviation files, and test
assertion counts against org-default direction and completeness rules.
"""

from __future__ import annotations

import re

from suppression_diff import deleted_paths
from suppression_markers import is_test_path
from suppression_parse import parse_deviations, parse_gates, parse_thresholds
from suppression_patterns import _ASSERTION

_SMALLER_IS_WEAKER = re.compile(
    r"(coverage$|^min_|_min$|maintainability_index$|cooldown_days$|^idempotence_runs$)"
)
_LARGER_IS_WEAKER = re.compile(
    r"(^max_|_max$|_max_|max_errors|max_days|timeout|limit|cyclomatic_complexity$"
    r"|(?:interval|retention)_days$|^viewport_width_min_css_px$)"
)
# From strict to weak. A linter threshold that names a higher severity reports less.
_LEVELS = ("style", "info", "low", "medium", "warning", "high", "error", "critical", "none")
_LEVEL_KEY = re.compile(r"(failure_threshold|fail_on_severity)$")
_REMOVAL_IS_WEAKER = re.compile(r"(deny_list|_fail_on|^supported_platforms)$")
_FALSE_IS_STRICT = {"sops_private_key_in_ci"}


def weaker_change(key: str, old: float, new: float) -> bool:
    """Return True when the new number is a lower bar for a known key.

    Args:
        key: Threshold key name from ``profile.thresholds.yml``.
        old: Previous numeric value.
        new: Updated numeric value.

    Returns:
        True when ``new`` weakens the threshold relative to ``old``.
    """
    if _LARGER_IS_WEAKER.search(key):
        return new > old
    if _SMALLER_IS_WEAKER.search(key):
        return new < old
    return False


def _rank(value: tuple[str, ...]) -> int:
    """Return the strictness rank of a severity. An unknown name is the weakest."""
    name = value[0].lower() if value else "none"
    return _LEVELS.index(name) if name in _LEVELS else len(_LEVELS)


def weaker_gate(key: str, old: tuple[str, ...], new: tuple[str, ...]) -> bool:
    """Return True when a value that is not a number is a lower bar.

    Args:
        key: Gate key name from ``profile.thresholds.yml``.
        old: Previous value as a tuple of scalars.
        new: Updated value as a tuple of scalars.

    Returns:
        True for a switched-off flag, a higher severity, or a shorter deny list.
        A license allow list is the caller's own list, so it is not compared.
    """
    if {old, new} == {("true",), ("false",)}:
        return new == (("true",) if key in _FALSE_IS_STRICT else ("false",))
    if _LEVEL_KEY.search(key):
        return _rank(new) > _rank(old)
    return bool(_REMOVAL_IS_WEAKER.search(key)) and bool(set(old) - set(new))


def threshold_problems(old_text: str, new_text: str, path: str) -> list[str]:
    """Return the gates that ``new_text`` lowers or removes.

    A stricter value and an unknown key are allowed.

    Args:
        old_text: Baseline thresholds YAML contents.
        new_text: Updated thresholds YAML contents.
        path: Repo-relative path included in error messages.

    Returns:
        List of formatted lowering errors.
    """
    numbers = parse_thresholds(new_text)
    before = parse_thresholds(old_text)
    gates = parse_gates(new_text)
    problems: list[str] = []
    for key, old in parse_gates(old_text).items():
        if key not in gates:
            problems.append(f"{path}: {key} removed")
        elif key in before and key in numbers:
            if weaker_change(key, before[key], numbers[key]):
                problems.append(
                    f"{path}: {key} lowered from {before[key]:g} to {numbers[key]:g}"
                )
        elif weaker_gate(key, old, gates[key]):
            problems.append(
                f"{path}: {key} lowered from {', '.join(old)} to {', '.join(gates[key])}"
            )
    return problems


def without_recorded(problems: list[str], deviations: list[dict[str, str]]) -> list[str]:
    """Drop the removed keys that an approved deviation names.

    A key that the pinned pack retired has to leave a vendored copy. A lowered
    value has no such exit.

    Args:
        problems: Messages from ``threshold_problems``.
        deviations: Parsed ``docs/guardrail-deviations.yml`` entries.

    Returns:
        The problems that are left.
    """
    allowed = tuple(
        f": {entry['key']} removed"
        for entry in deviations
        if {"key", "epic", "approved_by"} <= entry.keys()
    )
    return [item for item in problems if not (allowed and item.endswith(allowed))]


def deviation_gap_problems(old_text: str, new_text: str) -> list[str]:
    """Check new and changed deviation entries.

    Every new or changed entry names an epic and an approver. A changed
    ``repo_value`` is a new decision, so its review date changes too.

    Args:
        old_text: Baseline ``docs/guardrail-deviations.yml`` contents.
        new_text: Updated ``docs/guardrail-deviations.yml`` contents.

    Returns:
        List of errors for the new and changed entries.
    """
    before = {(entry["id"], entry.get("key")): entry for entry in parse_deviations(old_text)}
    problems: list[str] = []
    for entry in parse_deviations(new_text):
        old = before.get((entry["id"], entry.get("key")))
        if entry == old:
            continue
        name = f"docs/guardrail-deviations.yml: {entry['id']}"
        if "epic" not in entry or "approved_by" not in entry:
            problems.append(f"{name} needs epic and approved_by")
        elif old and _moved_without_review(old, entry):
            problems.append(f"{name} changes repo_value and keeps its review date")
    return problems


def _moved_without_review(old: dict[str, str], new: dict[str, str]) -> bool:
    """Return True when the recorded value moved and the review date did not."""
    return old.get("repo_value") != new.get("repo_value") and old.get("review") == new.get("review")


def _assertion_counts(pairs: list[tuple[str, str]]) -> dict[str, int]:
    """Count assertion lines per test file path.

    Args:
        pairs: ``(path, line)`` pairs from a unified diff.

    Returns:
        Mapping from test file path to assertion count.
    """
    found: dict[str, int] = {}
    for path, line in pairs:
        if is_test_path(path) and _ASSERTION.search(line):
            found[path] = found.get(path, 0) + 1
    return found


def assertion_advisories(
    added: list[tuple[str, str]], removed: list[tuple[str, str]]
) -> list[str]:
    """Emit advisories when a test file drops more assertions than it adds.

    Args:
        added: Added ``(path, line)`` pairs.
        removed: Removed ``(path, line)`` pairs.

    Returns:
        List of advisory messages.
    """
    added_counts = _assertion_counts(added)
    return [
        f"advisory: {path} removes assertions without replacements"
        for path, removed_count in _assertion_counts(removed).items()
        if removed_count > added_counts.get(path, 0)
    ]


def deleted_test_advisories(diff: str, removed: list[tuple[str, str]]) -> list[str]:
    """Emit advisories when a deleted test file carried assertions.

    Does not fail the check.

    Args:
        diff: Unified git diff text.
        removed: Removed ``(path, line)`` pairs.

    Returns:
        List of advisory messages for deleted test files.
    """
    messages: list[str] = []
    for path in deleted_paths(diff):
        if not is_test_path(path):
            continue
        count = sum(
            1 for item, line in removed if item == path and _ASSERTION.search(line)
        )
        messages.append(f"advisory: deleted test file {path} had {count} assertions")
    return messages
