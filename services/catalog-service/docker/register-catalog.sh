#!/bin/sh
set -eu
gateway="${CATALOG_GATEWAY_URL:-http://gateway:8080}"
catalog="${CATALOG_SERVICE_URL:-http://catalog-service:8082}"
for address in "$gateway" "$catalog"; do
    case "$address" in *[!a-zA-Z0-9:/._-]*) echo "Unsupported registration URL characters" >&2; exit 1 ;; esac
done
while true; do
    if curl --fail --silent --max-time 5 "$catalog/products" > /dev/null; then
        code=$(curl --silent --max-time 5 --output /dev/null --write-out '%{http_code}' \
            -H 'Content-Type: application/json' --data "{\"name\":\"catalog-service\",\"address\":\"$catalog\"}" \
            "$gateway/registry/register" || true)
        case "$code" in
            200|201) echo "Catalog registration confirmed" ;;
            400) echo "Catalog registration refused by Gateway validation; owner-approved allowlist update required" ;;
            *) echo "Catalog registry unavailable; retrying" ;;
        esac
    fi
    sleep 30
done
