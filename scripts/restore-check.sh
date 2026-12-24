#!/bin/sh
# The steps of commondevops common-restore-check (INFRA-DR-005, INFRA-DR-008), in the ops workflow
# and in the local gate. It backs up a seeded stack and restores it into the postgres of a second one.
#   sh scripts/restore-check.sh backup-list|restore-list|source|backup|scratch|restore|counts|cleanup
# The workflow gives BACKUP_DIR, DR_PASSWORD, and STACK (source or scratch).
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"

export COMPOSE_FILE=docker-compose.yml COMPOSE_DISABLE_ENV_FILE=1
export POSTGRES_USER=sports POSTGRES_DB=sports POSTGRES_PASSWORD="${DR_PASSWORD:-unused}"
export API_KEY=test-api-key-0123456789ab SEED_DEMO=1 SCHEDULE_ENABLED=false

# Each stack has its own project, ports, and proxy subnet, so neither meets a running local stack.
use_stack() {
	case "$1" in
	source) export COMPOSE_PROJECT_NAME=sports-dr-source POSTGRES_PORT=15442 API_PORT=18010 PROXY_SUBNET=10.213.77.32/28 ;;
	scratch) export COMPOSE_PROJECT_NAME=sports-dr-scratch POSTGRES_PORT=15443 API_PORT=18011 PROXY_SUBNET=10.213.77.48/28 ;;
	*)
		echo "restore-check: unknown stack: $1" >&2
		exit 64
		;;
	esac
}

# STORES="..." of a script, one name per line.
stores_of() {
	sed -n 's/^STORES="\(.*\)"$/\1/p' "$1" | tr ' ' '\n'
}

# The rows of every table and the triggers a user wrote, as {"sports_pg": {"public.events": 3}}.
# A lost trigger is a lost line, so the comparison of the workflow sees it.
counts() {
	. scripts/backup-lib.sh
	{
		table_counts "$POSTGRES_DB"
		trigger_list "$POSTGRES_DB" | awk -F '\t' '{ print "trigger " $1 " " $2 "\t1" }'
	} | awk -F '\t' 'BEGIN { printf "{\"sports_pg\": {" }
		{ printf "%s\"%s\": %d", (NR > 1 ? ", " : ""), $1, $2 }
		END { print "}}" }'
}

# The dump goes in, a second restore over its rows is refused, and --force replaces them.
restore() {
	dump="$BACKUP_DIR/catalog.dump"
	sh scripts/restore.sh "$dump"
	before="$(counts)"
	if sh scripts/restore.sh "$dump"; then
		echo "restore-check: restore.sh replaced rows without --force" >&2
		exit 1
	fi
	if [ "$(counts)" != "$before" ]; then
		echo "restore-check: a refused restore changed the database" >&2
		exit 1
	fi
	sh scripts/restore.sh --force "$dump"
}

case "${1:-}" in
backup-list)
	# The volumes of both Compose files are backed up or left out on purpose.
	sh scripts/check-backup.sh >&2
	stores_of scripts/backup.sh
	;;
restore-list) stores_of scripts/restore.sh ;;
source)
	use_stack source
	docker compose up --wait --build --quiet-pull postgres migrate api
	;;
backup)
	use_stack source
	sh scripts/backup.sh "$BACKUP_DIR"
	mv "$BACKUP_DIR"/sports-*.dump "$BACKUP_DIR/catalog.dump"
	;;
scratch)
	use_stack scratch
	docker compose up --wait --quiet-pull postgres
	;;
restore)
	use_stack scratch
	restore
	;;
counts)
	use_stack "${STACK:?source or scratch}"
	counts
	;;
cleanup)
	for stack in source scratch; do
		use_stack "$stack"
		docker compose down -v --remove-orphans
	done
	;;
*)
	echo "usage: restore-check.sh backup-list|restore-list|source|backup|scratch|restore|counts|cleanup" >&2
	exit 64
	;;
esac
