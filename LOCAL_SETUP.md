# Employee Leave Management MCP --- Local Setup

## 1. Start Docker Desktop

Ensure Docker Engine is running.

## 2. Start Project

``` bash
cd ~/Desktop/GenAI/my-first-mcp-server
docker compose up -d
```

Starts PostgreSQL, Keycloak and MCP Server.

## 3. Launch MCP Inspector

``` bash
npx -y @modelcontextprotocol/inspector
```

Open the URL printed in the terminal and keep Inspector running.

## 4. Connect MCP Server

-   Transport: Streamable HTTP
-   URL: `http://127.0.0.1:8000/mcp`
-   Client ID: `employee-leave-mcp-client`
-   Client Secret: Empty
-   Scopes: `openid profile email`

Click Connect and authenticate using Keycloak credentials.

## 5. Execute Tools

Tools → List Tools → Select Tool → Enter Parameters → Run Tool.

## 6. Application Flow

User → MCP Inspector → Keycloak OAuth → MCP Server → RBAC → Business Logic → PostgreSQL → Response

## 7. Stop Project

Stop Inspector using `Ctrl+C`. Then run:

``` bash
docker compose stop
```

## Local URLs

-   MCP Server: http://127.0.0.1:8000/mcp
-   MCP Inspector: http://127.0.0.1:6274 (use the generated URL if a token is required)
-   Keycloak: http://localhost:8080

**Note:** Local execution is verified. Cloud deployment is optional and pending.
