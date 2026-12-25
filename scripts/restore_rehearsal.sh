#!/bin/sh
# A restore rehearsal that touches nothing real (docs/backup-restore.md):
#   1. two throwaway PostgreSQL containers (data in memory), "source" and "target";
#   2. migrate the source and fill it with synthetic data (scripts/seed_synthetic.py);
#   3. back it up with pg_dump, restore into a new database on the target (another server);
#   4. compare the two (scripts/verify_restore.py) and check the migrations;
#   5. remove both containers.
#   scripts/restore_rehearsal.sh [output-dir]       default: backups/rehearsal
# Ports 5434 and 5435 on 127.0.0.1 (SOURCE_PORT, TARGET_PORT to change them).
set -eu

image="pgvector/pgvector@sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061"
source_name=jobmatch-rehearsal-source
target_name=jobmatch-rehearsal-target
source_port="${SOURCE_PORT:-5434}"
target_port="${TARGET_PORT:-5435}"
out="${1:-backups/rehearsal}"
mkdir -p "$out"
now() { python3 -c 'import time; print(f"{time.time():.3f}")'; }
elapsed() { python3 -c "print(f'{$2 - $1:.2f}')"; }

for name in "$source_name" "$target_name"; do
  if docker ps -a --format '{{.Names}}' | grep -qx "$name"; then
    echo "a container named $name exists; remove it or rename it first" >&2
    exit 2
  fi
done
cleanup() { docker rm -f "$source_name" "$target_name" > /dev/null 2>&1 || true; }
trap cleanup EXIT

for pair in "$source_name:$source_port" "$target_name:$target_port"; do
  docker run -d --name "${pair%%:*}" -e POSTGRES_USER=jobmatch -e POSTGRES_PASSWORD=jobmatch \
    -e POSTGRES_DB=jobmatch -p "127.0.0.1:${pair##*:}:5432" --tmpfs /var/lib/postgresql/data \
    "$image" > /dev/null
done
for name in "$source_name" "$target_name"; do
  until docker exec "$name" pg_isready -U jobmatch -d jobmatch -q; do sleep 1; done
done
sleep 2  # the image restarts the server once after its first initialisation

source_url="postgresql+psycopg://jobmatch:jobmatch@127.0.0.1:$source_port/jobmatch"
target_url="postgresql+psycopg://jobmatch:jobmatch@127.0.0.1:$target_port/jobmatch_restored"
JOBMATCH_DATABASE_URL="$source_url" uv run alembic upgrade head
uv run python scripts/seed_synthetic.py "$source_url"

t0="$(now)"
docker exec "$source_name" pg_dump -U jobmatch -d jobmatch --format=custom --compress=6 \
  > "$out/rehearsal.dump"
t1="$(now)"
docker exec "$target_name" createdb -U jobmatch jobmatch_restored
docker exec -i "$target_name" pg_restore -U jobmatch -d jobmatch_restored \
  --exit-on-error --single-transaction < "$out/rehearsal.dump"
t2="$(now)"
echo "backup: $(elapsed "$t0" "$t1") s, $(wc -c < "$out/rehearsal.dump" | tr -d ' ') bytes; restore: $(elapsed "$t1" "$t2") s"

echo "migration state of the restored database:"
JOBMATCH_DATABASE_URL="$target_url" uv run alembic current
JOBMATCH_DATABASE_URL="$target_url" uv run alembic check
uv run python scripts/verify_restore.py "$source_url" "$target_url" --report "$out/report.json"
