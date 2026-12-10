#!/usr/bin/env bash

set -euo pipefail

cd "$(dirname "$0")/.."

ENV_FILE=".env.production"
BACKUP_FILE="backups/employee_leave_db.dump"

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

if [[ ! -f "$BACKUP_FILE" ]]; then
    echo "ERROR: Database backup not found."
    exit 1
fi

# Load production environment variables
set -a
source "$ENV_FILE"
set +a

echo "Starting production PostgreSQL..."

"${COMPOSE[@]}" up -d --wait postgres

echo "Checking database initialization status..."

TABLE_COUNT=$(
    "${COMPOSE[@]}" exec -T postgres \
        psql -U "$POSTGRES_ADMIN_USER" \
        -d "$POSTGRES_DB" -Atc \
        "SELECT count(*) FROM pg_tables
         WHERE schemaname = 'public';"
)

if [[ "$TABLE_COUNT" != "0" ]]; then
    echo "ERROR: Employee database is not empty."
    echo "Aborting to prevent accidental data overwrite."
    exit 1
fi

echo "Creating restricted database users..."

"${COMPOSE[@]}" exec -T postgres \
    psql -U "$POSTGRES_ADMIN_USER" \
    -d postgres \
    -v ON_ERROR_STOP=1 <<SQL

CREATE ROLE "$POSTGRES_USER"
WITH LOGIN PASSWORD '$POSTGRES_PASSWORD'
NOSUPERUSER NOCREATEDB NOCREATEROLE
NOREPLICATION NOBYPASSRLS;

CREATE ROLE "$KEYCLOAK_DB_USER"
WITH LOGIN PASSWORD '$KEYCLOAK_DB_PASSWORD'
NOSUPERUSER NOCREATEDB NOCREATEROLE
NOREPLICATION NOBYPASSRLS;

CREATE DATABASE "$KEYCLOAK_DB_NAME"
OWNER "$KEYCLOAK_DB_USER";

REVOKE CONNECT ON DATABASE "$KEYCLOAK_DB_NAME"
FROM PUBLIC;

REVOKE CONNECT ON DATABASE "$POSTGRES_DB"
FROM PUBLIC;

GRANT CONNECT ON DATABASE "$POSTGRES_DB"
TO "$POSTGRES_USER";

SQL

echo "Restoring employee leave database..."

"${COMPOSE[@]}" exec -T postgres \
    pg_restore \
    -U "$POSTGRES_ADMIN_USER" \
    -d "$POSTGRES_DB" \
    --no-owner \
    --no-privileges \
    --single-transaction \
    --exit-on-error \
    < "$BACKUP_FILE"

echo "Configuring application database permissions..."

"${COMPOSE[@]}" exec -T postgres \
    psql -U "$POSTGRES_ADMIN_USER" \
    -d "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 <<SQL

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public
TO "$POSTGRES_USER";

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA public
TO "$POSTGRES_USER";

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO "$POSTGRES_USER";

ALTER DEFAULT PRIVILEGES
FOR ROLE "$POSTGRES_ADMIN_USER"
IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLES TO "$POSTGRES_USER";

ALTER DEFAULT PRIVILEGES
FOR ROLE "$POSTGRES_ADMIN_USER"
IN SCHEMA public
GRANT USAGE, SELECT
ON SEQUENCES TO "$POSTGRES_USER";

SQL

echo "Production database initialized successfully."
echo "Restricted application database user configured."
echo "Dedicated Keycloak database configured."