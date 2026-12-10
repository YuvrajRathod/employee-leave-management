from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    String,
    Integer,
    Text,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint
)

from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB

from src.database import Base


# ============================================================
# 1. EMPLOYEE MODEL
# ============================================================

class Employee(Base):

    __tablename__ = "employees"

    employee_id = Column(String(20), primary_key=True)

    name = Column(String(100), nullable=False)

    email = Column(
        String(150),
        unique=True,
        nullable=False
    )

    department = Column(String(100), nullable=False)

    designation = Column(String(100), nullable=False)

    role = Column(
        String(20),
        default="EMPLOYEE",
        nullable=False
    )

    manager_id = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        nullable=True
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Self-referencing relationship
    manager = relationship(
        "Employee",
        remote_side=[employee_id],
        backref="team_members"
    )

    leave_balances = relationship(
        "LeaveBalance",
        back_populates="employee"
    )

    leave_requests = relationship(
        "LeaveRequest",
        back_populates="employee",
        foreign_keys="LeaveRequest.employee_id"
    )

    __table_args__ = (
        CheckConstraint(
            "role IN ('EMPLOYEE', 'MANAGER', 'ADMIN')",
            name="valid_employee_role"
        ),
    )


# ============================================================
# 2. LEAVE TYPE MODEL
# ============================================================

class LeaveType(Base):

    __tablename__ = "leave_types"

    leave_type_id = Column(
        Integer,
        primary_key=True
    )

    name = Column(String(100), nullable=False)

    code = Column(
        String(10),
        unique=True,
        nullable=False
    )

    annual_quota = Column(Integer, nullable=False)

    description = Column(Text)

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    leave_balances = relationship(
        "LeaveBalance",
        back_populates="leave_type"
    )

    leave_requests = relationship(
        "LeaveRequest",
        back_populates="leave_type"
    )

    policies = relationship(
        "LeavePolicy",
        back_populates="leave_type"
    )

    __table_args__ = (
        CheckConstraint(
            "annual_quota >= 0",
            name="valid_annual_quota"
        ),
    )


# ============================================================
# 3. LEAVE BALANCE MODEL
# ============================================================

class LeaveBalance(Base):

    __tablename__ = "leave_balances"

    balance_id = Column(
        Integer,
        primary_key=True
    )

    employee_id = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        nullable=False
    )

    leave_type_id = Column(
        Integer,
        ForeignKey("leave_types.leave_type_id"),
        nullable=False
    )

    year = Column(Integer, nullable=False)

    total_days = Column(Integer, nullable=False)

    used_days = Column(
        Integer,
        default=0,
        nullable=False
    )

    carried_forward_days = Column(
        Integer,
        default=0,
        nullable=False
    )

    employee = relationship(
        "Employee",
        back_populates="leave_balances"
    )

    leave_type = relationship(
        "LeaveType",
        back_populates="leave_balances"
    )

    @property
    def remaining_days(self):
        return (
            self.total_days
            + self.carried_forward_days
            - self.used_days
        )

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "leave_type_id",
            "year",
            name="unique_employee_leave_balance"
        ),

        CheckConstraint(
            "total_days >= 0",
            name="valid_total_days"
        ),

        CheckConstraint(
            "used_days >= 0",
            name="valid_used_days"
        ),

        CheckConstraint(
            "carried_forward_days >= 0",
            name="valid_carried_forward_days"
        ),

        CheckConstraint(
            "used_days <= total_days + carried_forward_days",
            name="valid_leave_balance"
        ),
    )


# ============================================================
# 4. LEAVE REQUEST MODEL
# ============================================================

class LeaveRequest(Base):

    __tablename__ = "leave_requests"

    request_id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    employee_id = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        nullable=False
    )

    leave_type_id = Column(
        Integer,
        ForeignKey("leave_types.leave_type_id"),
        nullable=False
    )

    reason = Column(Text, nullable=False)

    status = Column(
        String(20),
        default="PENDING",
        nullable=False
    )

    total_days = Column(Integer, nullable=False)

    applied_on = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    reviewed_by = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        nullable=True
    )

    reviewed_on = Column(
        DateTime(timezone=True),
        nullable=True
    )

    rejection_reason = Column(
        Text,
        nullable=True
    )

    cancelled_on = Column(
        DateTime(timezone=True),
        nullable=True
    )

    cancellation_reason = Column(
        Text,
        nullable=True
    )

    employee = relationship(
        "Employee",
        back_populates="leave_requests",
        foreign_keys=[employee_id]
    )

    leave_type = relationship(
        "LeaveType",
        back_populates="leave_requests"
    )

    reviewer = relationship(
        "Employee",
        foreign_keys=[reviewed_by]
    )

    dates = relationship(
        "LeaveRequestDate",
        back_populates="leave_request",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', "
            "'REJECTED', 'CANCELLED')",
            name="valid_leave_status"
        ),

        CheckConstraint(
            "total_days > 0",
            name="valid_request_days"
        ),
    )


# ============================================================
# 5. LEAVE REQUEST DATE MODEL
# ============================================================

class LeaveRequestDate(Base):

    __tablename__ = "leave_request_dates"

    id = Column(
        Integer,
        primary_key=True
    )

    request_id = Column(
        String(36),
        ForeignKey(
            "leave_requests.request_id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    leave_date = Column(
        Date,
        nullable=False
    )

    leave_request = relationship(
        "LeaveRequest",
        back_populates="dates"
    )

    __table_args__ = (
        UniqueConstraint(
            "request_id",
            "leave_date",
            name="unique_request_date"
        ),
    )


# ============================================================
# 6. HOLIDAY MODEL
# ============================================================

class Holiday(Base):

    __tablename__ = "holidays"

    holiday_date = Column(
        Date,
        primary_key=True
    )

    name = Column(
        String(150),
        nullable=False
    )

    description = Column(
        Text,
        nullable=True
    )

    is_optional = Column(
        Boolean,
        default=False,
        nullable=False
    )


# ============================================================
# 7. LEAVE POLICY MODEL
# ============================================================

class LeavePolicy(Base):

    __tablename__ = "leave_policies"

    policy_id = Column(
        Integer,
        primary_key=True
    )

    leave_type_id = Column(
        Integer,
        ForeignKey("leave_types.leave_type_id"),
        nullable=False,
        unique=True
    )

    policy_details = Column(
        Text,
        nullable=False
    )

    min_notice_days = Column(
        Integer,
        default=0,
        nullable=False
    )

    max_consecutive_days = Column(
        Integer,
        nullable=True
    )

    requires_approval = Column(
        Boolean,
        default=True,
        nullable=False
    )

    carry_forward_allowed = Column(
        Boolean,
        default=False,
        nullable=False
    )

    max_carry_forward_days = Column(
        Integer,
        default=0,
        nullable=False
    )

    leave_type = relationship(
        "LeaveType",
        back_populates="policies"
    )

    __table_args__ = (
        CheckConstraint(
            "min_notice_days >= 0",
            name="valid_notice_days"
        ),

        CheckConstraint(
            "max_consecutive_days IS NULL OR "
            "max_consecutive_days > 0",
            name="valid_consecutive_days"
        ),

        CheckConstraint(
            "max_carry_forward_days >= 0",
            name="valid_carry_forward_limit"
        ),
    )


# ============================================================
# 8. USER CREDENTIAL MODEL
# ============================================================

class UserCredential(Base):

    __tablename__ = "user_credentials"

    credential_id = Column(
        Integer,
        primary_key=True
    )

    employee_id = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        unique=True,
        nullable=False
    )

    # Store Argon2id password hash, never plaintext
    password_hash = Column(
        Text,
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    failed_login_attempts = Column(
        Integer,
        default=0,
        nullable=False
    )

    locked_until = Column(
        DateTime(timezone=True),
        nullable=True
    )

    last_login = Column(
        DateTime(timezone=True),
        nullable=True
    )

    password_changed_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # One-to-one relationship with Employee
    employee = relationship(
        "Employee",
        backref=backref(
            "credential",
            uselist=False
        )
    )

    # One-to-many relationship with AuthSession
    sessions = relationship(
        "AuthSession",
        back_populates="credential"
    )

    # One-to-many relationship with AuditLog
    audit_logs = relationship(
        "AuditLog",
        back_populates="credential"
    )

    __table_args__ = (
        CheckConstraint(
            "failed_login_attempts >= 0",
            name="valid_failed_login_attempts"
        ),
    )


# ============================================================
# 9. AUTH SESSION MODEL
# ============================================================

class AuthSession(Base):

    __tablename__ = "auth_sessions"

    session_id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4())
    )

    credential_id = Column(
        Integer,
        ForeignKey("user_credentials.credential_id"),
        nullable=False,
        index=True
    )

    # Store SHA-256 hash of a random refresh token
    refresh_token_hash = Column(
        String(64),
        unique=True,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True
    )

    revoked_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    last_used_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    credential = relationship(
        "UserCredential",
        back_populates="sessions"
    )

    __table_args__ = (
        CheckConstraint(
            "expires_at > created_at",
            name="valid_session_expiry"
        ),
    )


# ============================================================
# 10. AUDIT LOG MODEL
# ============================================================

class AuditLog(Base):

    __tablename__ = "audit_logs"

    log_id = Column(
        Integer,
        primary_key=True
    )

    credential_id = Column(
        Integer,
        ForeignKey("user_credentials.credential_id"),
        nullable=True,
        index=True
    )

    action = Column(
        String(100),
        nullable=False,
        index=True
    )

    resource_type = Column(
        String(100),
        nullable=True
    )

    resource_id = Column(
        String(100),
        nullable=True
    )

    outcome = Column(
        String(20),
        nullable=False
    )

    # Structured event information.
    # Never store passwords or raw tokens here.
    details = Column(
        JSONB,
        nullable=True
    )

    # Supports IPv4 and IPv6 addresses
    ip_address = Column(
        String(45),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True
    )

    credential = relationship(
        "UserCredential",
        back_populates="audit_logs"
    )

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('SUCCESS', 'FAILURE', 'DENIED')",
            name="valid_audit_outcome"
        ),
    )

class ExternalIdentity(Base):
    __tablename__ = "external_identities"

    identity_id = Column(Integer, primary_key=True)

    employee_id = Column(
        String(20),
        ForeignKey("employees.employee_id"),
        nullable=False,
        index=True
    )

    issuer = Column(String(512), nullable=False)

    subject = Column(String(255), nullable=False)

    is_active = Column(Boolean, default=True, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    employee = relationship(
        "Employee",
        backref="external_identities"
    )

    __table_args__ = (
        UniqueConstraint(
            "issuer",
            "subject",
            name="uq_external_identity_issuer_subject"
        ),
    )