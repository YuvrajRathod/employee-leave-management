#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

ENV_FILE=".env.production"

COMPOSE=(
    docker compose
    --project-name employee-leave-production
    --env-file "$ENV_FILE"
    -f docker-compose.prod.yml
)

echo "=========================================="
echo "Employee Leave MCP - Production Deployment"
echo "=========================================="

# Validate required files
for file in \
    "$ENV_FILE" \
    "docker-compose.prod.yml" \
    "Caddyfile" \
    "backups/employee_leave_db.dump" \
    "backups/keycloak-realm.json"
do
    if [[ ! -f "$file" ]]; then
        echo "ERROR: Required file missing: $file"
        exit 1
    fi
done

# Load production environment variables
set -a
source "$ENV_FILE"
set +a

# Validate production domains
if [[ -z "${MCP_DOMAIN:-}" ||
      -z "${KEYCLOAK_DOMAIN:-}" ||
      "$MCP_DOMAIN" == *example.com ||
      "$KEYCLOAK_DOMAIN" == *example.com ]]; then

    echo "ERROR: Configure actual production domains first."
    exit 1
fi

# Validate required commands
for cmd in docker uv; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "ERROR: Required command not found: $cmd"
        exit 1
    fi
done

echo "Validating Docker Compose configuration..."

"${COMPOSE[@]}" config --quiet

# Prevent accidental redeployment over an existing database
if docker volume inspect \
    employee-leave-production_postgres_data \
    >/dev/null 2>&1; then

    echo "ERROR: Production database volume already exists."
    echo "This script is intended for fresh deployments only."
    exit 1
fi

echo "Preparing production Keycloak realm..."

uv run python scripts/prepare-production-realm.py

echo "Initializing production database..."

bash scripts/init-production-db.sh

echo "Importing production Keycloak realm..."

bash scripts/import-production-realm.sh

echo "Migrating external identity issuers..."

bash scripts/migrate-production-identities.sh

echo "Building and starting production services..."

"${COMPOSE[@]}" up -d --build

echo "Checking container status..."

"${COMPOSE[@]}" ps

echo "=========================================="
echo "Production containers started."
echo "=========================================="

echo "MCP Endpoint: https://${MCP_DOMAIN}/mcp"
echo "Keycloak: https://${KEYCLOAK_DOMAIN}"

echo "Pending verification:"
echo "- HTTPS certificates"
echo "- Keycloak user identities"
echo "- New demo user passwords"
echo "- OAuth authentication"
echo "- MCP connectivity"