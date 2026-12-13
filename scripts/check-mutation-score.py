#!/usr/bin/env python3
"""Fail when a mutation report is below mutation_score_min."""

import json
import sys
from pathlib import Path


def read_threshold(path: Path, key: str) -> str:
    """Return the raw value of one ``key:`` line."""
    for line in path.read_text(encoding="utf-8").splitlines():
        body = line.split("#", 1)[0].strip()
        if body.startswith(f"{key}:"):
            return body.split(":", 1)[1].strip()
    raise SystemExit(f"missing {key} in {path}")


def mutation_score(document: dict[str, object]) -> float:
    """Return the killed share of a Stryker report.

    Args:
        document: Parsed mutation JSON.

    Returns:
        A percentage from 0 to 100.
    """
    metrics = document.get("metrics")
    if isinstance(metrics, dict) and "mutationScore" in metrics:
        return float(metrics["mutationScore"])
    killed = 0
    survived = 0
    files = document.get("files")
    if isinstance(files, dict):
        for entry in files.values():
            killed, survived = _count_file(entry, killed, survived)
    total = killed + survived
    if total == 0:
        return 0
    return 100 * killed / total


def _count_file(entry: object, killed: int, survived: int) -> tuple[int, int]:
    """Count one file's mutants."""
    if not isinstance(entry, dict):
        return killed, survived
    mutants = entry.get("mutants")
    if not isinstance(mutants, list):
        return killed, survived
    for mutant in mutants:
        if not isinstance(mutant, dict):
            continue
        if mutant.get("status") == "Killed":
            killed += 1
        elif mutant.get("status") == "Survived":
            survived += 1
    return killed, survived


def main() -> None:
    """Compare a report with the floor in a profile file."""
    if len(sys.argv) != 3:
        raise SystemExit("usage: check-mutation-score.py <profile.thresholds.yml> <report.json>")
    floor = float(read_threshold(Path(sys.argv[1]), "mutation_score_min"))
    score = mutation_score(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    print(f"mutation score {score:.2f} floor {floor:.0f}")
    if score < floor:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
