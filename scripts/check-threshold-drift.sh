#!/bin/sh
# Fail when the web gates or the API mutation floor disagree with the pinned guardrails profiles.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"

python3 - <<'PY'
import sys
from pathlib import Path


def read_threshold(path: Path, key: str) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        body = line.split("#", 1)[0].strip()
        if body.startswith(f"{key}:"):
            return body.split(":", 1)[1].strip()
    raise SystemExit(f"missing {key} in {path}")


node = Path("docs/guardrails/node/profile.thresholds.yml")
python = Path("docs/guardrails/python/profile.thresholds.yml")
lines = read_threshold(node, "statement_coverage")
branches = read_threshold(node, "branch_coverage")
cc_max = read_threshold(python, "max_cyclomatic_complexity")
mutation = read_threshold(node, "mutation_score_min")
stryker = Path("web/stryker.config.json").read_text(encoding="utf-8")
package = Path("web/package.json").read_text(encoding="utf-8")
checks = {
    f'"break": {mutation}': stryker,
    f"--test-coverage-lines={lines}": package,
    f"--test-coverage-branches={branches}": package,
}
if read_threshold(Path("api/mutation-profile.yml"), "mutation_score_min") != read_threshold(
    python, "mutation_score_min"
):
    raise SystemExit("api/mutation-profile.yml differs from the pinned python profile")
missing = [needle for needle, haystack in checks.items() if needle not in haystack]
if missing:
    print("pinned gates drifted: " + ", ".join(missing), file=sys.stderr)
    raise SystemExit(1)
print(f"coverage {lines}/{branches} mutation {mutation} radon {cc_max}")
PY
