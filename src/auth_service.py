from datetime import datetime, timedelta, timezone
from typing import Optional

from src.database import SessionLocal
from src.security import SecurityService
from src.repository import EmployeeRepository

from src.auth_repository import (
    UserCredentialRepository,
    AuthSessionRepository,
    AuditLogRepository
)


# ============================================================
# AUTHENTICATION CONFIGURATION
# ============================================================

MAX_FAILED_LOGIN_ATTEMPTS = 5
ACCOUNT_LOCK_MINUTES = 15


# ============================================================
# AUTHENTICATION SERVICE
# ============================================================

class AuthService:

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    @staticmethod
    def _success(message: str, data=None) -> dict:

        return {
            "success": True,
            "message": message,
            "data": data
        }

    @staticmethod
    def _error(message: str) -> dict:

        return {
            "success": False,
            "message": message
        }

    @staticmethod
    def _employee_to_dict(employee) -> dict:

        return {
            "employee_id": employee.employee_id,
            "name": employee.name,
            "email": employee.email,
            "department": employee.department,
            "designation": employee.designation,
            "role": employee.role,
            "manager_id": employee.manager_id
        }

    @staticmethod
    def _validate_session(db, payload: dict):

        session = AuthSessionRepository.get_by_id(
            db,
            payload["sid"]
        )

        if session is None:
            raise ValueError("Invalid authentication session")

        if session.revoked_at is not None:
            raise ValueError("Session has been revoked")

        if session.expires_at <= AuthService._now():
            raise ValueError("Session has expired")

        credential = session.credential
        employee = credential.employee

        if employee.employee_id != payload["sub"]:
            raise ValueError("Invalid session identity")

        if not credential.is_active or not employee.is_active:
            raise ValueError("Account is inactive")

        return session

    # ========================================================
    # 1. CREATE EMPLOYEE CREDENTIALS
    # ========================================================

    @staticmethod
    def create_credentials(
        employee_id: str,
        password: str
    ) -> dict:

        """
        Internal account provisioning method.

        Do not expose directly as a public MCP tool.
        """

        try:

            employee_id = employee_id.strip().upper()

            password_hash = SecurityService.hash_password(
                password
            )

            with SessionLocal.begin() as db:

                employee = EmployeeRepository.lock_employee(
                    db,
                    employee_id
                )

                if employee is None:
                    return AuthService._error(
                        "Employee not found"
                    )

                if not employee.is_active:
                    return AuthService._error(
                        "Employee account is inactive"
                    )

                existing = (
                    UserCredentialRepository.get_by_employee_id(
                        db,
                        employee_id
                    )
                )

                if existing is not None:
                    return AuthService._error(
                        "Credentials already exist"
                    )

                credential = UserCredentialRepository.create(
                    db,
                    employee_id,
                    password_hash
                )

                AuditLogRepository.create(
                    db,
                    action="CREATE_CREDENTIALS",
                    outcome="SUCCESS",
                    resource_type="USER",
                    resource_id=employee_id,
                    details={"method": "internal_provisioning"}
                )

                return AuthService._success(
                    "Employee credentials created successfully",
                    {
                        "credential_id": credential.credential_id,
                        "employee_id": employee_id,
                        "email": employee.email
                    }
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 2. LOGIN
    # ========================================================

    @staticmethod
    def login(
        email: str,
        password: str,
        ip_address: Optional[str] = None
    ) -> dict:

        email = email.strip().lower()

        if not email or not password:

            return AuthService._error(
                "Invalid email or password"
            )

        with SessionLocal.begin() as db:

            credential = UserCredentialRepository.get_by_email(
                db,
                email,
                lock=True
            )

            if credential is None:

                AuditLogRepository.create(
                    db,
                    action="LOGIN",
                    outcome="FAILURE",
                    details={"reason": "Invalid credentials"},
                    ip_address=ip_address
                )

                return AuthService._error(
                    "Invalid email or password"
                )

            employee = credential.employee
            now = AuthService._now()

            if not credential.is_active or not employee.is_active:

                AuditLogRepository.create(
                    db,
                    action="LOGIN",
                    outcome="DENIED",
                    credential_id=credential.credential_id,
                    details={"reason": "Inactive account"},
                    ip_address=ip_address
                )

                return AuthService._error(
                    "Invalid email or password"
                )

            # Check temporary account lock

            if credential.locked_until is not None:

                if credential.locked_until > now:

                    AuditLogRepository.create(
                        db,
                        action="LOGIN",
                        outcome="DENIED",
                        credential_id=credential.credential_id,
                        details={"reason": "Account locked"},
                        ip_address=ip_address
                    )

                    return AuthService._error(
                        "Invalid email or password"
                    )

                UserCredentialRepository.reset_failed_attempts(
                    db,
                    credential
                )

            # Verify password

            valid_password = SecurityService.verify_password(
                password,
                credential.password_hash
            )

            if not valid_password:

                UserCredentialRepository.record_failed_login(
                    db,
                    credential
                )

                if (
                    credential.failed_login_attempts
                    >= MAX_FAILED_LOGIN_ATTEMPTS
                ):

                    UserCredentialRepository.lock_account(
                        db,
                        credential,
                        now + timedelta(
                            minutes=ACCOUNT_LOCK_MINUTES
                        )
                    )

                    AuditLogRepository.create(
                        db,
                        action="ACCOUNT_LOCKED",
                        outcome="SUCCESS",
                        credential_id=credential.credential_id,
                        details={
                            "lock_duration_minutes":
                                ACCOUNT_LOCK_MINUTES
                        },
                        ip_address=ip_address
                    )

                AuditLogRepository.create(
                    db,
                    action="LOGIN",
                    outcome="FAILURE",
                    credential_id=credential.credential_id,
                    details={"reason": "Invalid credentials"},
                    ip_address=ip_address
                )

                return AuthService._error(
                    "Invalid email or password"
                )

            # Generate refresh token

            refresh_token = (
                SecurityService.generate_refresh_token()
            )

            refresh_token_hash = (
                SecurityService.hash_refresh_token(
                    refresh_token
                )
            )

            # Create authentication session

            session = AuthSessionRepository.create(
                db,
                credential.credential_id,
                refresh_token_hash,
                SecurityService.get_refresh_token_expiry()
            )

            # Generate access token

            access_token = SecurityService.create_access_token(
                employee.employee_id,
                session.session_id
            )

            UserCredentialRepository.record_successful_login(
                db,
                credential
            )

            AuditLogRepository.create(
                db,
                action="LOGIN",
                outcome="SUCCESS",
                credential_id=credential.credential_id,
                resource_type="SESSION",
                resource_id=session.session_id,
                ip_address=ip_address
            )

            return AuthService._success(
                "Login successful",
                {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_type": "Bearer",
                    "expires_in": 900,
                    "session_id": session.session_id,
                    "employee": AuthService._employee_to_dict(
                        employee
                    )
                }
            )

    # ========================================================
    # 3. AUTHENTICATE ACCESS TOKEN
    # ========================================================

    @staticmethod
    def authenticate(access_token: str) -> dict:

        try:

            payload = SecurityService.decode_access_token(
                access_token
            )

            with SessionLocal() as db:

                session = AuthService._validate_session(
                    db,
                    payload
                )

                credential = session.credential
                employee = credential.employee

                return AuthService._success(
                    "Authentication successful",
                    {
                        "session_id": session.session_id,
                        "credential_id": credential.credential_id,
                        "employee": AuthService._employee_to_dict(
                            employee
                        )
                    }
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 4. REFRESH ACCESS TOKEN
    # ========================================================

    @staticmethod
    def refresh_access_token(
        refresh_token: str,
        ip_address: Optional[str] = None
    ) -> dict:

        try:

            token_hash = SecurityService.hash_refresh_token(
                refresh_token
            )

            with SessionLocal.begin() as db:

                existing_session = (
                    AuthSessionRepository.get_by_refresh_token_hash(
                        db,
                        token_hash
                    )
                )

                if existing_session is None:

                    AuditLogRepository.create(
                        db,
                        action="TOKEN_REFRESH",
                        outcome="FAILURE",
                        details={"reason": "Invalid refresh token"},
                        ip_address=ip_address
                    )

                    return AuthService._error(
                        "Invalid refresh token"
                    )

                # Lock credential before locking session

                credential = UserCredentialRepository.get_by_id(
                    db,
                    existing_session.credential_id,
                    lock=True
                )

                session = AuthSessionRepository.get_by_id(
                    db,
                    existing_session.session_id,
                    lock=True
                )

                if (
                    credential is None
                    or session is None
                    or not SecurityService.verify_refresh_token(
                        refresh_token,
                        session.refresh_token_hash
                    )
                ):

                    return AuthService._error(
                        "Invalid refresh token"
                    )

                if session.revoked_at is not None:

                    return AuthService._error(
                        "Session has been revoked"
                    )

                if session.expires_at <= AuthService._now():

                    return AuthService._error(
                        "Session has expired"
                    )

                employee = credential.employee

                if not credential.is_active or not employee.is_active:

                    return AuthService._error(
                        "Account is inactive"
                    )

                # Rotate refresh token

                new_refresh_token = (
                    SecurityService.generate_refresh_token()
                )

                new_refresh_hash = (
                    SecurityService.hash_refresh_token(
                        new_refresh_token
                    )
                )

                AuthSessionRepository.rotate_refresh_token(
                    db,
                    session,
                    new_refresh_hash
                )

                access_token = SecurityService.create_access_token(
                    employee.employee_id,
                    session.session_id
                )

                AuditLogRepository.create(
                    db,
                    action="TOKEN_REFRESH",
                    outcome="SUCCESS",
                    credential_id=credential.credential_id,
                    resource_type="SESSION",
                    resource_id=session.session_id,
                    ip_address=ip_address
                )

                return AuthService._success(
                    "Access token refreshed successfully",
                    {
                        "access_token": access_token,
                        "refresh_token": new_refresh_token,
                        "token_type": "Bearer",
                        "expires_in": 900,
                        "session_id": session.session_id
                    }
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 5. LOGOUT
    # ========================================================

    @staticmethod
    def logout(access_token: str) -> dict:

        try:

            payload = SecurityService.decode_access_token(
                access_token
            )

            with SessionLocal.begin() as db:

                existing_session = AuthService._validate_session(
                    db,
                    payload
                )

                credential = UserCredentialRepository.get_by_id(
                    db,
                    existing_session.credential_id,
                    lock=True
                )

                session = AuthSessionRepository.get_by_id(
                    db,
                    existing_session.session_id,
                    lock=True
                )

                if (
                    credential is None
                    or session is None
                    or session.revoked_at is not None
                ):

                    return AuthService._error(
                        "Session is no longer active"
                    )

                AuthSessionRepository.revoke_session(
                    db,
                    session
                )

                AuditLogRepository.create(
                    db,
                    action="LOGOUT",
                    outcome="SUCCESS",
                    credential_id=credential.credential_id,
                    resource_type="SESSION",
                    resource_id=session.session_id
                )

                return AuthService._success(
                    "Logout successful"
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 6. LOGOUT FROM ALL DEVICES
    # ========================================================

    @staticmethod
    def logout_all_devices(access_token: str) -> dict:

        try:

            payload = SecurityService.decode_access_token(
                access_token
            )

            with SessionLocal.begin() as db:

                session = AuthService._validate_session(
                    db,
                    payload
                )

                credential = UserCredentialRepository.get_by_id(
                    db,
                    session.credential_id,
                    lock=True
                )

                AuthService._validate_session(db, payload)

                revoked_count = (
                    AuthSessionRepository.revoke_all_sessions(
                        db,
                        credential.credential_id
                    )
                )

                AuditLogRepository.create(
                    db,
                    action="LOGOUT_ALL_DEVICES",
                    outcome="SUCCESS",
                    credential_id=credential.credential_id,
                    details={
                        "revoked_sessions": revoked_count
                    }
                )

                return AuthService._success(
                    "Logged out from all devices",
                    {
                        "revoked_sessions": revoked_count
                    }
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 7. CHANGE PASSWORD
    # ========================================================

    @staticmethod
    def change_password(
        access_token: str,
        current_password: str,
        new_password: str
    ) -> dict:

        try:

            payload = SecurityService.decode_access_token(
                access_token
            )

            with SessionLocal.begin() as db:

                session = AuthService._validate_session(
                    db,
                    payload
                )

                credential = UserCredentialRepository.get_by_id(
                    db,
                    session.credential_id,
                    lock=True
                )

                # Reload session after acquiring credential lock

                locked_session = AuthSessionRepository.get_by_id(
                    db,
                    session.session_id,
                    lock=True
                )

                if (
                    locked_session is None
                    or locked_session.revoked_at is not None
                    or locked_session.expires_at <= AuthService._now()
                    or not credential.is_active
                    or not credential.employee.is_active
                ):

                    return AuthService._error(
                        "Session is no longer active"
                    )

                if not SecurityService.verify_password(
                    current_password,
                    credential.password_hash
                ):

                    AuditLogRepository.create(
                        db,
                        action="CHANGE_PASSWORD",
                        outcome="FAILURE",
                        credential_id=credential.credential_id,
                        details={
                            "reason": "Incorrect current password"
                        }
                    )

                    return AuthService._error(
                        "Incorrect current password"
                    )

                if current_password == new_password:

                    return AuthService._error(
                        "New password must be different"
                    )

                new_password_hash = (
                    SecurityService.hash_password(
                        new_password
                    )
                )

                UserCredentialRepository.update_password(
                    db,
                    credential,
                    new_password_hash
                )

                revoked_count = (
                    AuthSessionRepository.revoke_all_sessions(
                        db,
                        credential.credential_id
                    )
                )

                AuditLogRepository.create(
                    db,
                    action="CHANGE_PASSWORD",
                    outcome="SUCCESS",
                    credential_id=credential.credential_id,
                    details={
                        "revoked_sessions": revoked_count
                    }
                )

                return AuthService._success(
                    "Password changed successfully. Please login again.",
                    {
                        "revoked_sessions": revoked_count
                    }
                )

        except ValueError as error:

            return AuthService._error(str(error))

    # ========================================================
    # 8. GET CURRENT USER
    # ========================================================

    @staticmethod
    def get_current_user(access_token: str) -> dict:

        result = AuthService.authenticate(access_token)

        if not result["success"]:
            return result

        return AuthService._success(
            "Current user retrieved successfully",
            result["data"]["employee"]
        )

    # ========================================================
    # 9. GET ACTIVE SESSIONS
    # ========================================================

    @staticmethod
    def get_active_sessions(access_token: str) -> dict:

        try:

            payload = SecurityService.decode_access_token(
                access_token
            )

            with SessionLocal() as db:

                current_session = AuthService._validate_session(
                    db,
                    payload
                )

                sessions = AuthSessionRepository.get_active_sessions(
                    db,
                    current_session.credential_id
                )

                data = [
                    {
                        "session_id": session.session_id,
                        "created_at": session.created_at.isoformat(),
                        "expires_at": session.expires_at.isoformat(),
                        "last_used_at": session.last_used_at.isoformat(),
                        "is_current_session": (
                            session.session_id
                            == current_session.session_id
                        )
                    }
                    for session in sessions
                ]

                return AuthService._success(
                    "Active sessions retrieved successfully",
                    data
                )

        except ValueError as error:

            return AuthService._error(str(error))