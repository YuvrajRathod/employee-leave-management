import base64
import hashlib
import secrets
import webbrowser
import hmac

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlencode, urlparse, parse_qs

import httpx

import asyncio

from src.remote_auth import (
    RemoteAuthService,
    KeycloakTokenVerifier
)

REDIRECT_URI = "http://127.0.0.1:8765/callback"

auth = RemoteAuthService()

# Generate PKCE code verifier and challenge
code_verifier = secrets.token_urlsafe(64)

code_challenge = base64.urlsafe_b64encode(
    hashlib.sha256(code_verifier.encode()).digest()
).decode().rstrip("=")

state = secrets.token_urlsafe(32)

authorization_result = {}


class CallbackHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        # Prevent authorization codes from appearing in logs
        pass

    def do_GET(self):

        parsed_url = urlparse(self.path)

        if parsed_url.path != "/callback":
            self.send_error(404)
            return

        params = parse_qs(parsed_url.query)

        received_state = params.get("state", [""])[0]

        if not hmac.compare_digest(received_state, state):
            self.send_error(400, "Invalid OAuth state")
            return

        if "error" in params:
            authorization_result["error"] = "Authorization failed"
            self.send_error(400, "Authorization failed")
            return

        code = params.get("code", [""])[0]

        if not code:
            self.send_error(400, "Authorization code missing")
            return

        authorization_result["code"] = code

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()

        self.wfile.write(
            b"Authorization completed. Return to your terminal."
        )


def main():

    authorization_endpoint = (
        f"{auth.issuer}/protocol/openid-connect/auth"
    )

    token_endpoint = (
        f"{auth.issuer}/protocol/openid-connect/token"
    )

    params = {
        "client_id": auth.client_id,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "openid profile email",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state,
        "prompt": "login"
    }

    authorization_url = (
        f"{authorization_endpoint}?{urlencode(params)}"
    )

    # Start temporary local callback server
    with HTTPServer(
        ("127.0.0.1", 8765),
        CallbackHandler
    ) as server:

        server.timeout = 180

        print("Opening Keycloak login page...")
        print("Please authenticate in your browser.")

        webbrowser.open(authorization_url)

        server.handle_request()

    if "code" not in authorization_result:
        print("Authorization failed or timed out.")
        return

    print("\nAuthorization code received successfully")

    # Exchange authorization code for access token
    response = httpx.post(
        token_endpoint,
        data={
            "grant_type": "authorization_code",
            "client_id": auth.client_id,
            "code": authorization_result["code"],
            "redirect_uri": REDIRECT_URI,
            "code_verifier": code_verifier
        },
        timeout=30
    )

    if response.status_code != 200:
        print("Token exchange failed:", response.status_code)
        return

    access_token = response.json().get("access_token")

    if not access_token:
        print("Access token missing")
        return

    print("Access token received successfully")

    # Verify JWT
    auth.verify_token(access_token)

    print("JWT verification passed successfully")
        # Test MCP-compatible token verification
    verifier = KeycloakTokenVerifier()

    mcp_token = asyncio.run(
        verifier.verify_token(access_token)
    )

    assert mcp_token is not None, "MCP token verification failed"
    assert mcp_token.claims is not None
    assert mcp_token.client_id == auth.client_id
    assert mcp_token.resource == auth.audience
    assert mcp_token.subject is not None

    print("\nMCP TokenVerifier test passed successfully")
    print("Client ID:", mcp_token.client_id)
    print("Resource:", mcp_token.resource)
    print("Scopes:", mcp_token.scopes)
    print("Employee ID:", mcp_token.claims["employee_id"])
    print("Role:", mcp_token.claims["role"])

    # Resolve PostgreSQL employee identity
    employee = auth.authenticate(access_token)

    print("\nAuthenticated Employee")
    print("-" * 40)

    print("Employee ID:", employee["employee_id"])
    print("Name:", employee["name"])
    print("Email:", employee["email"])
    print("Role:", employee["role"])
    print("Department:", employee["department"])
    print("Designation:", employee["designation"])
    print("Manager ID:", employee["manager_id"])

    print("-" * 40)
    print("Remote authentication test passed successfully")


if __name__ == "__main__":
    main()