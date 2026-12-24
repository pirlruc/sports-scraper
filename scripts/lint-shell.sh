#!/bin/sh
# ShellCheck and shfmt for the shell scripts (SHELL-LINT-001, SHELL-LINT-002), here and in CI.
set -eu

cd "$(git rev-parse --show-toplevel)"
SHELLCHECK_IMAGE=koalaman/shellcheck@sha256:c9a9cafadb136460fb5a362f6d111427486be1762adb3493d80a56a53c1cc00f
SHFMT_IMAGE=mvdan/shfmt@sha256:204a4d2d876123342ad394bd9a28fb91e165abc03868790d4b39cfa73233f150

in_image() {
	docker run --rm -u "$(id -u):$(id -g)" -v "$PWD:/mnt:ro" -w /mnt "$@"
}

# These are checked at every severity.
set -- scripts/backup.sh scripts/restore.sh scripts/backup-lib.sh scripts/check-backup.sh \
	scripts/restore-check.sh scripts/check-proxy-trust.sh scripts/lint-shell.sh
in_image "$SHELLCHECK_IMAGE" -x -P SCRIPTDIR -s sh "$@"
in_image "$SHFMT_IMAGE" -d "$@"

# The older scripts keep the error threshold of the org profile.
in_image "$SHELLCHECK_IMAGE" -S error -x -P SCRIPTDIR scripts/check-pins.sh scripts/check-threshold-drift.sh \
	scripts/check-workflow-callers.sh scripts/check-forwarded.sh scripts/e2e-env.sh scripts/run-ops-local.sh
echo "lint-shell ok"
