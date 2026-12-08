import os
import secrets
import hashlib
import hmac

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import jwt

from dotenv import load_dotenv
from pwdlib import PasswordHash


# ============================================================
# 1. ENVIRONMENT CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

JWT_ALGORITHM = "HS256"

JWT_ISSUER = "employee-leave-management"

JWT_AUDIENCE = "employee-leave-api"

ACCESS_TOKEN_EXPIRE_MINUTES = 15

REFRESH_TOKEN_EXPIRE_DAYS = 7


# ============================================================
# 2. PASSWORD HASHING CONFIGURATION
# ============================================================

password_hasher = PasswordHash.recommended()


# ============================================================
# 3. SECURITY SERVICE
# ============================================================

class SecurityService:

    # --------------------------------------------------------
    # Validate JWT configuration
    # --------------------------------------------------------

    @staticmethod
    def _get_secret_key() -> str:

        if not JWT_SECRET_KEY:
            raise ValueError(
                "JWT_SECRET_KEY is not configured"
            )

        if len(JWT_SECRET_KEY.encode("utf-8")) < 32:
            raise ValueError(
                "JWT_SECRET_KEY must be at least 32 bytes"
            )

        return JWT_SECRET_KEY

    # --------------------------------------------------------
    # Hash password
    # --------------------------------------------------------

    @staticmethod
    def hash_password(password: str) -> str:

        if not password or len(password) < 12:
            raise ValueError(
                "Password must contain at least 12 characters"
            )

        if len(password) > 128:
            raise ValueError(
                "Password cannot exceed 128 characters"
            )

        return password_hasher.hash(password)

    # --------------------------------------------------------
    # Verify password
    # --------------------------------------------------------

    @staticmethod
    def verify_password(
        plain_password: str,
        hashed_password: str
    ) -> bool:

        if not plain_password or not hashed_password:
            return False

        if len(plain_password) > 128:
            return False

        try:
            return password_hasher.verify(
                plain_password,
                hashed_password
            )

        except (ValueError, TypeError):
            return False

    # --------------------------------------------------------
    # Generate JWT access token
    # --------------------------------------------------------

    @staticmethod
    def create_access_token(
        employee_id: str,
        session_id: str
    ) -> str:

        if not employee_id or not session_id:
            raise ValueError(
                "Employee ID and session ID are required"
            )

        now = datetime.now(timezone.utc)

        expires_at = now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        )

        payload = {
            "sub": employee_id,
            "sid": session_id,
            "jti": str(uuid4()),
            "type": "access",
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
            "iat": now,
            "nbf": now,
            "exp": expires_at
        }

        return jwt.encode(
            payload,
            SecurityService._get_secret_key(),
            algorithm=JWT_ALGORITHM
        )

    # --------------------------------------------------------
    # Decode and validate JWT access token
    # --------------------------------------------------------

    @staticmethod
    def decode_access_token(token: str) -> dict:

        if not token:
            raise ValueError(
                "Access token is required"
            )

        try:

            payload = jwt.decode(
                token,
                SecurityService._get_secret_key(),
                algorithms=[JWT_ALGORITHM],
                issuer=JWT_ISSUER,
                audience=JWT_AUDIENCE,
                options={
                    "require": [
                        "sub",
                        "sid",
                        "jti",
                        "type",
                        "iss",
                        "aud",
                        "iat",
                        "nbf",
                        "exp"
                    ]
                }
            )

            if payload.get("type") != "access":
                raise ValueError("Invalid token type")

            for claim in ("sub", "sid", "jti"):

                value = payload.get(claim)

                if not isinstance(value, str) or not value.strip():
                    raise ValueError(
                        f"Invalid token claim: {claim}"
                    )

            return payload

        except jwt.ExpiredSignatureError:
            raise ValueError("Access token has expired") from None

        except jwt.InvalidTokenError:
            raise ValueError("Invalid access token") from None

    # --------------------------------------------------------
    # Generate secure refresh token
    # --------------------------------------------------------

    @staticmethod
    def generate_refresh_token() -> str:

        return secrets.token_urlsafe(64)

    # --------------------------------------------------------
    # Hash refresh token
    # --------------------------------------------------------

    @staticmethod
    def hash_refresh_token(refresh_token: str) -> str:

        if not refresh_token:
            raise ValueError(
                "Refresh token is required"
            )

        return hashlib.sha256(
            refresh_token.encode("utf-8")
        ).hexdigest()

    # --------------------------------------------------------
    # Verify refresh token
    # --------------------------------------------------------

    @staticmethod
    def verify_refresh_token(
        refresh_token: str,
        stored_token_hash: str
    ) -> bool:

        if not refresh_token or not stored_token_hash:
            return False

        generated_hash = SecurityService.hash_refresh_token(
            refresh_token
        )

        return hmac.compare_digest(
            generated_hash,
            stored_token_hash
        )

    # --------------------------------------------------------
    # Calculate refresh token expiration
    # --------------------------------------------------------

    @staticmethod
    def get_refresh_token_expiry() -> datetime:

        return datetime.now(timezone.utc) + timedelta(
            days=REFRESH_TOKEN_EXPIRE_DAYS
        )