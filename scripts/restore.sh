#!/bin/sh
# Restore every store of the stack from a backup (INFRA-DR-008).
# Usage: sh scripts/restore.sh [--force] [--database NAME] DUMP
#
# It starts postgres if it is not running, waits until the database is ready, and restores into
# POSTGRES_DB, or into the database named by --database (created when it does not exist). It
# refuses a database that holds rows, apart from the migration marker, unless --force is given.
# With --force, every object that the dump holds is dropped and created again.
#
# The restore never disables triggers: no --disable-triggers and no session_replication_role. The
# change feed relies on the triggers of the schema, and a restore with triggers off keeps the
# provisional feed values that the triggers would have replaced. Stop web, worker, and api before
# a restore into the live database, and start them after (README, Backup and restore).
# COMPOSE_FILE and COMPOSE_PROJECT_NAME pick the stack. The default file is docker-compose.prod.yml.
#
# STORES and EXCLUDED are the same lists as in backup.sh, and check-backup.sh compares them.
set -eu

STORES="sports_pg"
EXCLUDED="sports_cache"

. "$(dirname "$0")/backup-lib.sh"

force=0
database=""
dump=""
while [ "$#" -gt 0 ]; do
	case "$1" in
	--force) force=1 ;;
	--database)
		shift
		database="${1:?--database needs a name}"
		;;
	-*)
		echo "usage: restore.sh [--force] [--database NAME] DUMP" >&2
		exit 64
		;;
	*) dump="$1" ;;
	esac
	shift
done
if [ ! -s "${dump:?usage: restore.sh [--force] [--database NAME] DUMP}" ]; then
	echo "error: $dump is missing or empty" >&2
	exit 66
fi

# Start postgres only when it is not running, so a restore never recreates a running container.
if [ -z "$(compose ps --status running --quiet postgres)" ]; then
	compose up -d --wait postgres
fi
wait_ready
compose exec -T postgres pg_restore --list <"$dump" >/dev/null

if [ -z "$database" ]; then
	database="$(container_var POSTGRES_DB)"
fi
case "$database" in
[A-Za-z_]*) ;;
*)
	echo "error: bad database name: $database" >&2
	exit 64
	;;
esac
case "$database" in
*[!A-Za-z0-9_]*)
	echo "error: bad database name: $database" >&2
	exit 64
	;;
esac

exists="$(printf "SELECT 1 FROM pg_database WHERE datname = '%s';\n" "$database" | sql postgres)"
if [ -z "$exists" ]; then
	printf 'CREATE DATABASE "%s";\n' "$database" | sql postgres
else
	rows="$(table_counts "$database" | awk -F '\t' '$1 !~ /\.alembic_version$/ { total += $2 } END { print total + 0 }')"
	if [ "$rows" -gt 0 ] && [ "$force" -ne 1 ]; then
		echo "error: database $database holds $rows rows. Nothing was changed. Pass --force to replace its content." >&2
		exit 73
	fi
fi

in_postgres pg_restore "$database" --clean --if-exists --no-owner --exit-on-error <"$dump"
echo "restored ($STORES) into $database from $dump; not restored: $EXCLUDED"
