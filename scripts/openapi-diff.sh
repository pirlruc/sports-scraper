#!/usr/bin/env bash
# Fail when the revised OpenAPI document breaks the base document.
# oasdiff 1.42.0 is checksum-pinned (CI-039). An image tag was not published
# on GHCR for that version, so the check uses the release archive.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${1:-}"
REVISED="${2:-}"
URL="${OASDIFF_URL:-https://github.com/oasdiff/oasdiff/releases/download/v1.42.0/oasdiff_1.42.0_linux_amd64.tar.gz}"
SUM="${OASDIFF_SHA256:-38e86350eac8a1cb6e0dfe2e87b0fee04ebb44f552e2db693ce7284cbaed9462}"
BIN="${OASDIFF:-}"

if [[ -z "${BASE}" || -z "${REVISED}" ]]; then
	echo "usage: openapi-diff.sh BASE REVISED" >&2
	exit 2
fi
if [[ ! -f "${REVISED}" ]]; then
	echo "note: ${REVISED} is missing; nothing to check"
	exit 0
fi
if [[ ! -f "${BASE}" ]]; then
	echo "note: base ${BASE} is missing; treating the document as new"
	exit 0
fi

# APP-HTTP-004: breaking OpenAPI changes are allowed when info.version major increases.
if python3 - "${BASE}" "${REVISED}" <<'PY'; then
import json
import sys

def major(path: str) -> int:
    with open(path, encoding="utf-8") as fh:
        version = str(json.load(fh).get("info", {}).get("version", "0.0.0"))
    head = version.split(".", 1)[0].lstrip("v")
    return int(head) if head.isdigit() else 0

base_major = major(sys.argv[1])
rev_major = major(sys.argv[2])
if rev_major > base_major:
    print(f"note: APP-HTTP-004 major version bump ({base_major} -> {rev_major}); breaking OpenAPI diff exempted")
    sys.exit(0)
sys.exit(1)
PY
	exit 0
fi

if [[ -z "${BIN}" ]]; then
	archive="${ROOT}/.oasdiff/oasdiff.tar.gz"
	cd "${ROOT}"
	# shellcheck source=scripts/fetch-verified.sh
	source scripts/fetch-verified.sh
	mkdir -p "${ROOT}/.oasdiff"
	if [[ ! -x "${ROOT}/.oasdiff/oasdiff" ]]; then
		fetch_verified "${URL}" "${archive}" "${SUM}"
		tar -xzf "${archive}" -C "${ROOT}/.oasdiff"
	fi
	BIN="${ROOT}/.oasdiff/oasdiff"
fi

"${BIN}" breaking --fail-on ERR "${BASE}" "${REVISED}"
