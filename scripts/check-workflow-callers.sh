#!/bin/sh
# Local stand-in for the hosted callers that have no offline tool (GS-LOCAL-001).
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"
COMMON=f7932e71ccde0323e83423dc58a2633d8d1a6341
CONTAINER=ddad4e921bbc52089d9b18ca6f1886cf6a3065ef
NODE=1a9ec968f5df5572ad839592a792e703b1f1d4de
PYTHON=c062711dfefb96233b34f7ed4cd115f080213a96

require() {
	file=$1
	needle=$2
	if ! grep -F -q "${needle}" "${file}"; then
		echo "missing ${needle} in ${file}" >&2
		exit 1
	fi
}

require .github/workflows/ops.yml "common-pins-verify.yml@${COMMON}"
require .github/workflows/ops.yml "common-scaffold-verify.yml@${COMMON}"
require .github/workflows/ops.yml "common-threshold-drift.yml@${COMMON}"
require .github/workflows/ops.yml "common-suppression-diff.yml@${COMMON}"
require .github/workflows/security.yml "common-dependency-review.yml@${COMMON}"
require .github/workflows/security.yml "common-codeql.yml@${COMMON}"
require .github/workflows/security.yml "languages: python,javascript-typescript,actions"
require .github/workflows/security.yml "common-scorecard.yml@${COMMON}"
require .github/workflows/security.yml "AGPL-3.0-only,AGPL-3.0-or-later,SSPL-1.0,BUSL-1.1,CC-BY-NC-4.0,CC-BY-NC-SA-4.0,CC-BY-NC-ND-4.0,GPL-2.0-only,CDDL-1.0,CDDL-1.1,EPL-1.0,MPL-1.1,BSD-4-Clause,CPL-1.0"
require .github/workflows/ci.yml 'Commons-Clause", "CC-BY-NC", "GPL-2.0-only", "CDDL-1.0", "CDDL-1.1", "EPL-1.0", "MPL-1.1", "BSD-4-Clause", "CPL-1.0"'
require .github/workflows/release.yml '"CC-BY-NC","GPL-2.0-only","CDDL-1.0","CDDL-1.1","EPL-1.0","MPL-1.1","BSD-4-Clause","CPL-1.0"'
require .github/workflows/ops.yml "common-policy.yml@${COMMON}"
require .github/workflows/ops.yml "common-migration.yml@${COMMON}"
require .github/workflows/openapi.yml "common-openapi-diff.yml@${COMMON}"
require .github/workflows/images.yml "common-image-guard.yml@${COMMON}"
require .github/workflows/release.yml "common-version-preflight.yml@${COMMON}"
require .github/workflows/release.yml "common-release-digests.yml@${COMMON}"
require .github/workflows/ci.yml "python-quality.yml@${PYTHON}"
require .github/workflows/web-ci.yml "node-quality.yml@${NODE}"
require .github/workflows/web-ci.yml "node-e2e.yml@${NODE}"
require .github/workflows/mutation-node.yml "node-mutation.yml@${NODE}"
require .github/workflows/images.yml "container-lint.yml@${CONTAINER}"
require .github/workflows/images.yml "container-build.yml@${CONTAINER}"
require .github/workflows/images.yml "container-scan.yml@${CONTAINER}"
require .github/workflows/images.yml "container-publish.yml@${CONTAINER}"
require .github/workflows/images.yml "container-compose-smoke.yml@${CONTAINER}"
require .github/workflows/images.yml "image_name: sports-scraper-api"
require .github/workflows/images.yml "image_name: sports-scraper-web"
require .github/workflows/images.yml "sign: true"
require .github/workflows/release.yml "common-release.yml@${COMMON}"
require .github/workflows/release.yml "attach_sbom: true"
require .github/workflows/release.yml "sign: false"
require .github/workflows/rescan.yml "container-published-rescan.yml@${CONTAINER}"
require .github/workflows/rescan.yml "common-deviation-reminder.yml@${COMMON}"
echo "workflow callers ok"
