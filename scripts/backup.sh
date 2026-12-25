#!/bin/sh
# Backs up the production database (docker-compose.prod.yml) to a file on this machine.
#   scripts/backup.sh [directory]            default: backups/
# Environment: COMPOSE_PROJECT (default jobmatch-prod), BACKUP_KEEP_DAYS (default 14).
#
# pg_dump --format=custom: one compressed file, consistent (one snapshot of the database while
# the app keeps running), restorable table by table. Copy the file off this machine
# afterwards: a backup on the same disk dies with it (docs/backup-restore.md).
set -eu

dir="${1:-backups}"
project="${COMPOSE_PROJECT:-jobmatch-prod}"
keep_days="${BACKUP_KEEP_DAYS:-14}"
mkdir -p "$dir"
chmod 700 "$dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="$dir/jobmatch-$stamp.dump"

# Written under a temporary name and renamed when complete: a half-written file never looks
# like a backup.
docker compose -f docker-compose.prod.yml -p "$project" exec -T db \
  pg_dump --username jobmatch --dbname jobmatch --format=custom --compress=6 > "$file.partial"
# The archive must be readable, or it isn't a backup.
docker compose -f docker-compose.prod.yml -p "$project" exec -T db \
  pg_restore --list < "$file.partial" > /dev/null
mv "$file.partial" "$file"
chmod 600 "$file"
( cd "$dir" && shasum -a 256 "$(basename "$file")" > "$(basename "$file").sha256" )
echo "backup written: $file ($(wc -c < "$file" | tr -d ' ') bytes)"

# Old backups of this kind, in this directory only.
find "$dir" -name 'jobmatch-*.dump*' -type f -mtime +"$keep_days" -print -delete
