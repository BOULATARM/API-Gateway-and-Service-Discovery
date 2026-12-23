#!/bin/sh
set -eu
database_url="${SPRING_DATASOURCE_URL:-${CATALOG_DATABASE_URL:-jdbc:sqlite:/app/data/catalog.db}}"
case "$database_url" in
    jdbc:postgresql:*)
        # PostgreSQL is provisioned/migrated separately: no SQLite initialization.
        export SPRING_DATASOURCE_URL="$database_url"
        if [ -n "${CATALOG_DATABASE_PASSWORD_FILE:-}" ]; then
            CATALOG_DATABASE_PASSWORD="$(cat "$CATALOG_DATABASE_PASSWORD_FILE")"
            export CATALOG_DATABASE_PASSWORD
        fi
        exec "$@"
        ;;
    jdbc:sqlite:/*) database="${database_url#jdbc:sqlite:}" ;;
    *) echo "Container SQLite URL must reference an absolute file path" >&2; exit 1 ;;
esac
case "$database" in *\?*|*\#*) echo "SQLite URI query/fragment is not supported by container initialization" >&2; exit 1 ;; esac
export SPRING_DATASOURCE_URL="$database_url"
case "${CATALOG_INIT_DEMO:-true}" in true|false) : ;; *) echo "CATALOG_INIT_DEMO must be true or false" >&2; exit 1 ;; esac
mkdir -p "$(dirname "$database")"
if [ ! -e "$database" ]; then
    umask 077
    temporary="${database}.init.$$"
    trap 'rm -f "$temporary"' 0 HUP INT TERM
    {
        printf 'BEGIN IMMEDIATE;\n'
        cat /app/docker/schema.sql
        case "${CATALOG_INIT_DEMO:-true}" in
            true) cat /app/docker/demo-seed.sql ;;
            false) : ;;
            *) echo "CATALOG_INIT_DEMO must be true or false" >&2; exit 1 ;;
        esac
        printf 'COMMIT;\n'
    } | sqlite3 -bail "$temporary"
    [ "$(sqlite3 -readonly "$temporary" 'PRAGMA integrity_check;')" = ok ]
    # Atomic link: never overwrite a database created by another initializer.
    if ln "$temporary" "$database" 2>/dev/null; then
        echo "Initialized a new Catalog SQLite database from approved SQL"
    else
        [ -s "$database" ] || exit 1
    fi
    rm -f "$temporary"
    trap - 0 HUP INT TERM
fi
[ "$(sqlite3 -readonly "$database" 'PRAGMA integrity_check;')" = ok ] || { echo "SQLite integrity check failed" >&2; exit 1; }
sqlite3 -readonly "$database" 'SELECT id,name,category,price,image,description FROM products LIMIT 0;'
exec "$@"
