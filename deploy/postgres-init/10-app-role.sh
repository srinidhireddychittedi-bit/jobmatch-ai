#!/bin/sh
# Runs once, when the database volume is first created (the postgres image's init hook).
# The API and the worker connect as jobmatch_app, which may read and write rows but not change
# the schema or drop tables. Migrations run as the owner (POSTGRES_USER).
set -eu
app_password="$(cat /run/secrets/app_db_password)"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v app_password="$app_password" -v owner="$POSTGRES_USER" -v db="$POSTGRES_DB" <<'SQL'
CREATE ROLE jobmatch_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE :"db" TO jobmatch_app;
GRANT USAGE ON SCHEMA public TO jobmatch_app;
-- For every table and sequence the owner creates later (the migrations).
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO jobmatch_app;
ALTER DEFAULT PRIVILEGES FOR ROLE :"owner" IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO jobmatch_app;
SQL
