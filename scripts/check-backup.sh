#!/bin/sh
# The backup and the restore name the same stores, and those cover every named volume of the Compose
# files (INFRA-DR-008). scripts/restore-check.sh proves the round trip.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

# The value of a variable that a script sets on a line of its own, such as STORES="sports_pg".
list_of() {
	sed -n "s/^$2=\"\\(.*\\)\"\$/\\1/p" "$1" | tr ' ' '\n' | sort | grep . || true
}

fail() {
	echo "check-backup: $*" >&2
	exit 1
}

check_stores() {
	backed_up="$(list_of scripts/backup.sh STORES)"
	restored="$(list_of scripts/restore.sh STORES)"
	left_out="$(list_of scripts/backup.sh EXCLUDED)"
	left_out_restore="$(list_of scripts/restore.sh EXCLUDED)"
	test -n "$backed_up" || fail "scripts/backup.sh names no store"
	[ "$backed_up" = "$restored" ] || fail "backup.sh stores ($backed_up) differ from restore.sh stores ($restored)"
	[ "$left_out" = "$left_out_restore" ] || fail "backup.sh and restore.sh leave out different volumes"
	overlap="$(printf '%s\n%s\n' "$backed_up" "$left_out" | sort | uniq -d)"
	test -z "$overlap" || fail "a volume is both backed up and left out: $overlap"

	expected="$(printf '%s\n%s\n' "$backed_up" "$left_out" | grep . | sort)"
	# Dummy values: the files require them, and the check reads only the names of the volumes.
	for file in docker-compose.yml docker-compose.prod.yml; do
		volumes="$(POSTGRES_USER=x POSTGRES_PASSWORD=x POSTGRES_DB=x API_KEY=x SPORTS_VERSION=x \
			SPORTS_API_DIGEST=sha256:0 SPORTS_WEB_DIGEST=sha256:0 \
			docker compose -f "$file" config --volumes | sort)"
		[ "$volumes" = "$expected" ] || fail "$file has volumes ($volumes) that are not the backed up and left out volumes ($expected)"
	done

	# A restore with triggers off keeps the provisional values that the triggers replace.
	if grep -v '^[[:space:]]*#' scripts/backup.sh scripts/restore.sh scripts/backup-lib.sh |
		grep -E -e '--disable-triggers|session_replication_role'; then
		fail "a restore must not disable triggers"
	fi
	echo "check-backup stores ok: backed up ($backed_up), left out ($left_out)"
}

check_stores
