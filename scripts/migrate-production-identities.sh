#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

ENV_FILE=".env.production"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "ERROR: Production environment file not found."
    exit 1
fi

set -a
source "$ENV_FILE"
set +a

COMPOSE=(
    docker compose
    --project-name employee-leave-production
    --env-file "$ENV_FILE"
    -f docker-compose.prod.yml
)

# Validate production domain
if [[ -z "${KEYCLOAK_DOMAIN:-}" ||
      "$KEYCLOAK_DOMAIN" == *example.com ]]; then
    echo "ERROR: Configure the production Keycloak domain first."
    exit 1
fi

OLD_ISSUER="http://localhost:8080/realms/employee-leave-management"

NEW_ISSUER="https://${KEYCLOAK_DOMAIN}/realms/employee-leave-management"

echo "Migrating production external identities..."

"${COMPOSE[@]}" exec -T postgres \
    psql \
    -U "$POSTGRES_ADMIN_USER" \
    -d "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 \
    -v old_issuer="$OLD_ISSUER" \
    -v new_issuer="$NEW_ISSUER" <<'SQL'

BEGIN;

UPDATE external_identities
SET issuer = :'new_issuer'
WHERE issuer = :'old_issuer';

SELECT issuer, COUNT(*) AS mapped_users
FROM external_identities
GROUP BY issuer;

COMMIT;

SQL

echo "Production identity migration completed."