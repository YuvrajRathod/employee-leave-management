import json
import os
from pathlib import Path

from dotenv import dotenv_values


ROOT_DIR = Path(__file__).resolve().parent.parent

ENV_FILE = ROOT_DIR / ".env.production"
SOURCE_FILE = ROOT_DIR / "backups/keycloak-realm.json"
TARGET_FILE = ROOT_DIR / "backups/keycloak-production-realm.json"

CLIENT_ID = "employee-leave-mcp-client"
REALM_NAME = "employee-leave-management"


def main():
    if not ENV_FILE.exists():
        raise SystemExit("Production environment file not found.")

    if not SOURCE_FILE.exists():
        raise SystemExit("Keycloak realm backup not found.")

    config = dotenv_values(ENV_FILE)

    mcp_domain = config.get("MCP_DOMAIN", "")
    keycloak_domain = config.get("KEYCLOAK_DOMAIN", "")

    if (
        not mcp_domain
        or not keycloak_domain
        or mcp_domain.endswith("example.com")
        or keycloak_domain.endswith("example.com")
    ):
        raise SystemExit("Configure actual production domains first.")

    realm = json.loads(SOURCE_FILE.read_text())

    if realm.get("realm") != REALM_NAME:
        raise SystemExit("Unexpected realm name.")

    audience = f"https://{mcp_domain}/mcp"

    client = next(
        (
            client
            for client in realm.get("clients", [])
            if client.get("clientId") == CLIENT_ID
        ),
        None,
    )

    if client is None:
        raise SystemExit("MCP OAuth client not found.")

    # Production realm settings
    realm["enabled"] = True
    realm["sslRequired"] = "external"
    realm["registrationAllowed"] = False
    realm["bruteForceProtected"] = True

    realm.setdefault("attributes", {}).pop(
        "frontendUrl", None
    )

    # OAuth client security
    client["publicClient"] = True
    client["standardFlowEnabled"] = True
    client["directAccessGrantsEnabled"] = False
    client["implicitFlowEnabled"] = False
    client["serviceAccountsEnabled"] = False

    client.setdefault("attributes", {})[
        "pkce.code.challenge.method"
    ] = "S256"

    # Keep callbacks restricted to the local MCP Inspector.
    # External client callbacks will be configured later.
    client["redirectUris"] = [
        "http://127.0.0.1:6274/oauth/callback"
    ]

    client["webOrigins"] = [
        "http://127.0.0.1:6274"
    ]

    client["rootUrl"] = ""
    client["baseUrl"] = ""
    client["adminUrl"] = ""

    # Update MCP audience mapper
    mapper_found = False

    for mapper in client.get("protocolMappers", []):
        if mapper.get("name") == "mcp-server-audience":
            mapper.setdefault("config", {})[
                "included.custom.audience"
            ] = audience

            mapper_found = True

    if not mapper_found:
        raise SystemExit("MCP audience mapper not found.")

    # Preserve user IDs but remove existing credentials.
    # New passwords must be assigned after realm import.
    for user in realm.get("users", []):
        user["credentials"] = []
        user["enabled"] = False

    # Save separate production realm securely
    fd = os.open(
        TARGET_FILE,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    with os.fdopen(fd, "w") as file:
        json.dump(realm, file, indent=2)

    print("Production realm prepared successfully.")
    print("Realm:", REALM_NAME)
    print("OAuth client:", CLIENT_ID)
    print("Audience:", audience)
    print("Users preserved:", len(realm.get("users", [])))
    print("Existing user credentials removed.")
    print("Users disabled until new passwords are configured.")
    print("Output:", TARGET_FILE.name)


if __name__ == "__main__":
    main()