#!/bin/sh
set -eu
CATALOG_APP_PASSWORD=$(cat /run/secrets/catalog_app_password)
export CATALOG_APP_PASSWORD
psql --no-psqlrc --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv app_password CATALOG_APP_PASSWORD
CREATE ROLE catalog_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'app_password';
\unset app_password
REVOKE ALL ON DATABASE catalog_db FROM PUBLIC;
GRANT CONNECT ON DATABASE catalog_db TO catalog_app;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA catalog AUTHORIZATION catalog_app;
ALTER ROLE catalog_app IN DATABASE catalog_db SET search_path = catalog;
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
REVOKE CONNECT ON DATABASE template1 FROM PUBLIC;
SQL
unset CATALOG_APP_PASSWORD
