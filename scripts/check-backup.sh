#!/bin/sh
# Checks of the backup and the restore (INFRA-DR-008). Run from anywhere in the repository.
#   sh scripts/check-backup.sh stores      the two scripts name the same stores, and they cover
#                                          every named volume of the Compose files
#   sh scripts/check-backup.sh roundtrip   back up the running stack, restore into a scratch
#                                          database, and compare the rows of every table and the
#                                          triggers. COMPOSE_FILE and COMPOSE_PROJECT_NAME name
#                                          the running stack. The stack should hold seeded rows.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
. scripts/backup-lib.sh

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

check_roundtrip() {
	scratch="sports_roundtrip"
	work="$(mktemp -d)"
	trap 'rm -rf "$work"; printf "DROP DATABASE IF EXISTS %s;\n" "$scratch" | sql postgres >/dev/null 2>&1 || true' EXIT

	printf 'DROP DATABASE IF EXISTS %s;\n' "$scratch" | sql postgres
	sh scripts/backup.sh "$work"
	dump="$(ls "$work"/sports-*.dump)"

	live="$(container_var POSTGRES_DB)"
	table_counts "$live" >"$work/live.counts"
	trigger_list "$live" >"$work/live.triggers"
	total="$(awk -F '\t' '{ total += $2 } END { print total + 0 }' "$work/live.counts")"
	[ "$total" -gt 0 ] || fail "the live database has no rows, so the round trip proves nothing"

	sh scripts/restore.sh --database "$scratch" "$dump"
	table_counts "$scratch" >"$work/scratch.counts"
	trigger_list "$scratch" >"$work/scratch.triggers"
	diff -u "$work/live.counts" "$work/scratch.counts" || fail "row counts differ after the restore"
	diff -u "$work/live.triggers" "$work/scratch.triggers" || fail "triggers differ after the restore"

	# A database that holds rows is refused without --force, and is left as it was.
	if sh scripts/restore.sh --database "$scratch" "$dump"; then
		fail "restore.sh overwrote a database that holds rows without --force"
	fi
	table_counts "$scratch" | diff -u "$work/live.counts" - || fail "a refused restore changed the database"
	sh scripts/restore.sh --force --database "$scratch" "$dump"
	table_counts "$scratch" | diff -u "$work/live.counts" - || fail "row counts differ after a forced restore"

	echo "check-backup roundtrip ok: $(wc -l <"$work/live.counts") tables, $total rows, $(wc -l <"$work/live.triggers") triggers"
}

case "${1:-}" in
stores) check_stores ;;
roundtrip) check_roundtrip ;;
*) fail "usage: check-backup.sh stores|roundtrip" ;;
esac
