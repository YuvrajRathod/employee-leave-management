import os
import logging
from typing import Optional

import jwt
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.database import SessionLocal
from src.models import ExternalIdentity


logger = logging.getLogger(__name__)


class RemoteAuthenticationError(Exception):
    """Raised when remote authentication fails."""
    pass


class RemoteAuthService:

    def __init__(self):

        self.issuer = os.getenv("KEYCLOAK_ISSUER")
        self.client_id = os.getenv("KEYCLOAK_CLIENT_ID")
        self.audience = os.getenv("KEYCLOAK_AUDIENCE")
        self.jwks_url = os.getenv("KEYCLOAK_JWKS_URL")

        self._validate_configuration()

        self.jwks_client = PyJWKClient(
            self.jwks_url,
            cache_jwk_set=True,
            lifespan=300,
            timeout=10
        )

    def _validate_configuration(self):

        required_variables = {
            "KEYCLOAK_ISSUER": self.issuer,
            "KEYCLOAK_CLIENT_ID": self.client_id,
            "KEYCLOAK_AUDIENCE": self.audience,
            "KEYCLOAK_JWKS_URL": self.jwks_url
        }

        missing = [
            name
            for name, value in required_variables.items()
            if not value
        ]

        if missing:
            raise ValueError(
                f"Missing Keycloak configuration: {', '.join(missing)}"
            )

    def verify_token(self, access_token: str) -> dict:
        """Verify a Keycloak JWT access token."""

        if not access_token or not isinstance(access_token, str):
            raise RemoteAuthenticationError("Access token is required")

        if len(access_token) > 16384:
            raise RemoteAuthenticationError("Invalid access token")

        try:

            header = jwt.get_unverified_header(access_token)

            if header.get("alg") != "RS256":
                raise RemoteAuthenticationError(
                    "Unsupported token signing algorithm"
                )

            if not header.get("kid"):
                raise RemoteAuthenticationError(
                    "Missing signing key identifier"
                )

            signing_key = self.jwks_client.get_signing_key_from_jwt(
                access_token
            )

            payload = jwt.decode(
                access_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={
                    "require": [
                        "exp",
                        "iat",
                        "iss",
                        "sub",
                        "aud"
                    ]
                },
                leeway=5
            )

            if payload.get("typ") != "Bearer":
                raise RemoteAuthenticationError(
                    "Invalid token type"
                )

            if payload.get("azp") != self.client_id:
                raise RemoteAuthenticationError(
                    "Unauthorized OAuth client"
                )

            subject = payload.get("sub")

            if not isinstance(subject, str) or not subject.strip():
                raise RemoteAuthenticationError(
                    "Invalid token subject"
                )

            return payload

        except jwt.ExpiredSignatureError:
            raise RemoteAuthenticationError(
                "Access token has expired"
            ) from None

        except jwt.InvalidAudienceError:
            raise RemoteAuthenticationError(
                "Invalid token audience"
            ) from None

        except jwt.InvalidIssuerError:
            raise RemoteAuthenticationError(
                "Invalid token issuer"
            ) from None

        except jwt.PyJWTError:
            logger.warning("Keycloak token verification failed")

            raise RemoteAuthenticationError(
                "Invalid or unverifiable access token"
            ) from None

    def get_employee_identity(self, payload: dict) -> dict:
        """Resolve a verified external identity to an employee."""

        issuer = payload.get("iss")
        subject = payload.get("sub")

        if issuer != self.issuer or not subject:
            raise RemoteAuthenticationError(
                "Invalid external identity"
            )

        with SessionLocal() as db:

            identity = db.scalar(
                select(ExternalIdentity)
                .options(
                    joinedload(ExternalIdentity.employee)
                )
                .where(
                    ExternalIdentity.issuer == issuer,
                    ExternalIdentity.subject == subject,
                    ExternalIdentity.is_active.is_(True)
                )
            )

            if identity is None:
                raise RemoteAuthenticationError(
                    "External identity is not registered"
                )

            employee = identity.employee

            if employee is None or not employee.is_active:
                raise RemoteAuthenticationError(
                    "Employee account is inactive"
                )

            return {
                "identity_id": identity.identity_id,
                "employee_id": employee.employee_id,
                "name": employee.name,
                "email": employee.email,
                "role": employee.role,
                "department": employee.department,
                "designation": employee.designation,
                "manager_id": employee.manager_id,
                "issuer": issuer,
                "subject": subject
            }

    def authenticate(self, access_token: str) -> dict:
        """Verify the token and resolve the employee identity."""

        payload = self.verify_token(access_token)

        return self.get_employee_identity(payload)

    def get_current_user(
        self,
        access_token: str
    ) -> Optional[dict]:
        """Return the authenticated employee or None."""

        try:
            return self.authenticate(access_token)

        except RemoteAuthenticationError:
            return None

import asyncio

from mcp.server.auth.provider import TokenVerifier, AccessToken


class KeycloakTokenVerifier(TokenVerifier):
    """MCP-compatible Keycloak bearer token verifier."""

    def __init__(self):
        self.auth_service = RemoteAuthService()

    async def verify_token(
        self,
        token: str
    ) -> Optional[AccessToken]:

        try:
            # Run synchronous JWT verification outside
            # the asynchronous MCP event loop.
            payload = await asyncio.to_thread(
                self.auth_service.verify_token,
                token
            )

            # Resolve authenticated Keycloak identity
            # to the corresponding PostgreSQL employee.
            employee = await asyncio.to_thread(
                self.auth_service.get_employee_identity,
                payload
            )

            scope = payload.get("scope", "")

            if not isinstance(scope, str):
                return None

            scopes = scope.split()

            return AccessToken(
                token=token,
                client_id=payload["azp"],
                scopes=scopes,
                expires_at=int(payload["exp"]),
                resource=self.auth_service.audience,
                subject=payload["sub"],
                claims={
                    "issuer": payload["iss"],
                    "identity_id": employee["identity_id"],
                    "employee_id": employee["employee_id"],
                    "name": employee["name"],
                    "email": employee["email"],
                    "role": employee["role"],
                    "department": employee["department"],
                    "manager_id": employee["manager_id"]
                }
            )

        except RemoteAuthenticationError:
            logger.warning(
                "MCP bearer token authentication denied"
            )
            return None

        except Exception:
            logger.error(
                "MCP token verification encountered an error"
            )
            return None