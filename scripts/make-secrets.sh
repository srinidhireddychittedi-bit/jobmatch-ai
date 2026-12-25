#!/bin/sh
# Creates the secret files docker-compose.prod.yml mounts, with random values.
#   scripts/make-secrets.sh [directory]      default: deploy/secrets
# Never overwrites a file that exists (rotating a secret is in docs/operations.md).
# The Groq key file is created empty: write the key into it yourself to enable the LLM.
set -eu

dir="${1:-deploy/secrets}"
mkdir -p "$dir"
# Only this user can list or enter the directory. The files inside are readable by others
# (0644) because the containers' users (postgres, uid 10001) must read them through the
# bind mount; the directory permission keeps other people on this machine out.
chmod 700 "$dir"

random() { openssl rand -hex 32; }

write() {
  if [ -e "$dir/$1" ]; then
    echo "kept     $dir/$1 (exists)"
  else
    printf '%s' "$2" > "$dir/$1"
    chmod 644 "$dir/$1"
    echo "created  $dir/$1"
  fi
}

owner_password="$(random)"
app_password="$(random)"
if [ -e "$dir/postgres_password" ] || [ -e "$dir/app_db_password" ]; then
  owner_password="$(cat "$dir/postgres_password")"
  app_password="$(cat "$dir/app_db_password")"
fi
write postgres_password "$owner_password"
write app_db_password "$app_password"
write migrate_database_url "postgresql+psycopg://jobmatch:${owner_password}@db:5432/jobmatch"
write jobmatch_database_url "postgresql+psycopg://jobmatch_app:${app_password}@db:5432/jobmatch"
write jobmatch_jwt_secret "$(random)"
write jobmatch_groq_api_key ""
