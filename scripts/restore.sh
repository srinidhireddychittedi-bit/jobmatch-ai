#!/bin/sh
# Restores a backup into a NEW database next to the live one; never over it.
#   scripts/restore.sh backups/jobmatch-<stamp>.dump jobmatch_restore
# Environment: COMPOSE_PROJECT (default jobmatch-prod).
#
# Then check it (scripts/verify_restore.py, or the steps in docs/backup-restore.md) and switch
# over by renaming databases while the api and worker are stopped. The old database stays as
# it was until you drop it yourself.
set -eu

file="$1"
target="$2"
project="${COMPOSE_PROJECT:-jobmatch-prod}"
case "$target" in
  jobmatch) echo "refusing to restore over the live database 'jobmatch'" >&2; exit 2 ;;
  *[!a-z0-9_]*|"") echo "database name: lower-case letters, digits and _ only" >&2; exit 2 ;;
esac
if [ -f "$file.sha256" ]; then
  ( cd "$(dirname "$file")" && shasum -a 256 -c "$(basename "$file").sha256" )
fi

compose() { docker compose -f docker-compose.prod.yml -p "$project" "$@"; }
if compose exec -T db psql -U jobmatch -d postgres -tAc \
     "SELECT 1 FROM pg_database WHERE datname = '$target'" | grep -q 1; then
  echo "database '$target' exists already; choose another name" >&2
  exit 2
fi
compose exec -T db createdb --username jobmatch "$target"
start="$(date +%s)"
# --exit-on-error: a restore that hits an error stops, instead of leaving a half database
# that looks fine. --single-transaction: all or nothing.
compose exec -T db pg_restore --username jobmatch --dbname "$target" \
  --exit-on-error --single-transaction < "$file"
echo "restored into '$target' in $(( $(date +%s) - start )) s"
