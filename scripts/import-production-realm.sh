#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

ENV_FILE=".env.production"
REALM_FILE="backups/keycloak-production-realm.json"

COMPOSE=(
    docker compose
    --project-name employee-leave-production
    --env-file "$ENV_FILE"
    -f docker-compose.prod.yml
)

# Validate required files
if [[ ! -f "$ENV_FILE" ]]; then
    echo "ERROR: Production environment file not found."
    exit 1
fi

if [[ ! -f "$REALM_FILE" ]]; then
    echo "ERROR: Production realm file not found."
    echo "Run prepare-production-realm.py first."
    exit 1
fi

echo "Checking production PostgreSQL..."

"${COMPOSE[@]}" up -d --wait postgres

echo "Stopping production Keycloak..."

"${COMPOSE[@]}" stop keycloak

echo "Importing production Keycloak realm..."

"${COMPOSE[@]}" run --rm --no-deps \
    -v "$PWD/$REALM_FILE:/tmp/production-realm.json:ro" \
    keycloak \
    import \
    --file /tmp/production-realm.json \
    --override false

echo "Keycloak realm import command completed."
echo "Verify the realm and user identities before enabling access."