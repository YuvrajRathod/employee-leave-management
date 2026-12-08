from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select, func, update
from sqlalchemy.orm import Session, selectinload

from src.models import (
    Employee,
    UserCredential,
    AuthSession,
    AuditLog
)


# ============================================================
# 1. USER CREDENTIAL REPOSITORY
# ============================================================

class UserCredentialRepository:

    @staticmethod
    def create(
        db: Session,
        employee_id: str,
        password_hash: str
    ) -> UserCredential:

        credential = UserCredential(
            employee_id=employee_id,
            password_hash=password_hash,
            is_active=True,
            failed_login_attempts=0
        )

        db.add(credential)
        db.flush()

        return credential

    @staticmethod
    def get_by_id(
        db: Session,
        credential_id: int,
        lock: bool = False
    ) -> Optional[UserCredential]:

        statement = (
            select(UserCredential)
            .options(
                selectinload(UserCredential.employee)
            )
            .where(
                UserCredential.credential_id == credential_id
            )
        )

        if lock:
            statement = statement.with_for_update()
            statement = statement.execution_options(
                populate_existing=True
            )

        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_by_employee_id(
        db: Session,
        employee_id: str,
        lock: bool = False
    ) -> Optional[UserCredential]:

        statement = (
            select(UserCredential)
            .options(
                selectinload(UserCredential.employee)
            )
            .where(
                UserCredential.employee_id
                == employee_id.strip().upper()
            )
        )

        if lock:
            statement = statement.with_for_update()
            statement = statement.execution_options(
                populate_existing=True
            )

        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_by_email(
        db: Session,
        email: str,
        lock: bool = False
    ) -> Optional[UserCredential]:

        statement = (
            select(UserCredential)
            .join(
                Employee,
                UserCredential.employee_id
                == Employee.employee_id
            )
            .options(
                selectinload(UserCredential.employee)
            )
            .where(
                func.lower(Employee.email)
                == email.strip().lower()
            )
        )

        if lock:
            statement = statement.with_for_update(
                of=UserCredential
            )

            statement = statement.execution_options(
                populate_existing=True
            )

        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def record_failed_login(
        db: Session,
        credential: UserCredential
    ) -> UserCredential:

        credential.failed_login_attempts += 1

        db.flush()

        return credential

    @staticmethod
    def lock_account(
        db: Session,
        credential: UserCredential,
        locked_until: datetime
    ) -> UserCredential:

        credential.locked_until = locked_until

        db.flush()

        return credential

    @staticmethod
    def reset_failed_attempts(
        db: Session,
        credential: UserCredential
    ) -> UserCredential:

        credential.failed_login_attempts = 0
        credential.locked_until = None

        db.flush()

        return credential

    @staticmethod
    def record_successful_login(
        db: Session,
        credential: UserCredential
    ) -> UserCredential:

        credential.last_login = datetime.now(timezone.utc)
        credential.failed_login_attempts = 0
        credential.locked_until = None

        db.flush()

        return credential

    @staticmethod
    def update_password(
        db: Session,
        credential: UserCredential,
        password_hash: str
    ) -> UserCredential:

        credential.password_hash = password_hash

        credential.password_changed_at = datetime.now(
            timezone.utc
        )

        db.flush()

        return credential

    @staticmethod
    def update_account_status(
        db: Session,
        credential: UserCredential,
        is_active: bool
    ) -> UserCredential:

        credential.is_active = is_active

        db.flush()

        return credential


# ============================================================
# 2. AUTH SESSION REPOSITORY
# ============================================================

class AuthSessionRepository:

    @staticmethod
    def create(
        db: Session,
        credential_id: int,
        refresh_token_hash: str,
        expires_at: datetime
    ) -> AuthSession:

        session = AuthSession(
            credential_id=credential_id,
            refresh_token_hash=refresh_token_hash,
            expires_at=expires_at
        )

        db.add(session)
        db.flush()

        return session

    @staticmethod
    def get_by_id(
        db: Session,
        session_id: str,
        lock: bool = False
    ) -> Optional[AuthSession]:

        statement = (
            select(AuthSession)
            .options(
                selectinload(
                    AuthSession.credential
                ).selectinload(
                    UserCredential.employee
                )
            )
            .where(
                AuthSession.session_id == session_id
            )
        )

        if lock:
            statement = statement.with_for_update()

            statement = statement.execution_options(
                populate_existing=True
            )

        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_by_refresh_token_hash(
        db: Session,
        refresh_token_hash: str,
        lock: bool = False
    ) -> Optional[AuthSession]:

        statement = (
            select(AuthSession)
            .options(
                selectinload(
                    AuthSession.credential
                ).selectinload(
                    UserCredential.employee
                )
            )
            .where(
                AuthSession.refresh_token_hash
                == refresh_token_hash
            )
        )

        if lock:
            statement = statement.with_for_update()

            statement = statement.execution_options(
                populate_existing=True
            )

        return db.execute(statement).scalar_one_or_none()

    @staticmethod
    def get_active_sessions(
        db: Session,
        credential_id: int
    ) -> list[AuthSession]:

        now = datetime.now(timezone.utc)

        statement = (
            select(AuthSession)
            .where(
                AuthSession.credential_id == credential_id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now
            )
            .order_by(
                AuthSession.created_at.desc()
            )
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def rotate_refresh_token(
        db: Session,
        session: AuthSession,
        new_refresh_token_hash: str
    ) -> AuthSession:

        session.refresh_token_hash = new_refresh_token_hash

        session.last_used_at = datetime.now(
            timezone.utc
        )

        db.flush()

        return session

    @staticmethod
    def update_last_used(
        db: Session,
        session: AuthSession
    ) -> AuthSession:

        session.last_used_at = datetime.now(
            timezone.utc
        )

        db.flush()

        return session

    @staticmethod
    def revoke_session(
        db: Session,
        session: AuthSession
    ) -> AuthSession:

        if session.revoked_at is None:

            session.revoked_at = datetime.now(
                timezone.utc
            )

            db.flush()

        return session

    @staticmethod
    def revoke_all_sessions(
        db: Session,
        credential_id: int
    ) -> int:

        statement = (
            update(AuthSession)
            .where(
                AuthSession.credential_id == credential_id,
                AuthSession.revoked_at.is_(None)
            )
            .values(
                revoked_at=datetime.now(timezone.utc)
            )
        )

        result = db.execute(statement)

        db.flush()

        return result.rowcount


# ============================================================
# 3. AUDIT LOG REPOSITORY
# ============================================================

class AuditLogRepository:

    @staticmethod
    def create(
        db: Session,
        action: str,
        outcome: str,
        credential_id: Optional[int] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Optional[dict] = None,
        ip_address: Optional[str] = None
    ) -> AuditLog:

        if outcome not in (
            "SUCCESS",
            "FAILURE",
            "DENIED"
        ):
            raise ValueError("Invalid audit outcome")

        audit_log = AuditLog(
            credential_id=credential_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            outcome=outcome,
            details=details,
            ip_address=ip_address
        )

        db.add(audit_log)
        db.flush()

        return audit_log

    @staticmethod
    def get_logs(
        db: Session,
        credential_id: Optional[int] = None,
        action: Optional[str] = None,
        outcome: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> list[AuditLog]:

        if not 1 <= limit <= 500:
            raise ValueError(
                "Limit must be between 1 and 500"
            )

        if offset < 0:
            raise ValueError(
                "Offset cannot be negative"
            )

        statement = select(AuditLog)

        if credential_id is not None:
            statement = statement.where(
                AuditLog.credential_id == credential_id
            )

        if action is not None:
            statement = statement.where(
                AuditLog.action == action
            )

        if outcome is not None:
            statement = statement.where(
                AuditLog.outcome == outcome
            )

        statement = (
            statement
            .order_by(
                AuditLog.created_at.desc(),
                AuditLog.log_id.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return list(db.scalars(statement).all())