
import logging
import re

from typing import Optional
from uuid import UUID

from src.database import SessionLocal
from src.authorization import (
    AuthorizationService,
    AuthorizationError,
    AuthenticatedUser
)
from src.auth_repository import AuditLogRepository


logger = logging.getLogger(__name__)


class AuthorizationAudit:

    # ========================================================
    # ALLOWED AUDIT ACTIONS
    # ========================================================

    VALID_ACTIONS = frozenset({
        "AUTHORIZATION_DENIED",
        "AUTHENTICATION_DENIED",
        "IDENTITY_SPOOFING",
        "AUTHORIZATION_GRANTED"
    })

    VALID_OUTCOMES = frozenset({
        "SUCCESS",
        "FAILURE",
        "DENIED"
    })

    VALID_RESOURCE_TYPES = frozenset({
        "EMPLOYEE",
        "TEAM",
        "LEAVE_REQUEST",
        "MCP_TOOL"
    })

    VALID_TOOLS = (
        AuthorizationService.COMMON_PERMISSIONS
        | AuthorizationService.MANAGEMENT_PERMISSIONS
    )

    # ========================================================
    # SAFE AUDIT DATA
    # ========================================================

    @staticmethod
    def _safe_tool_name(tool_name: str) -> str:

        if (
            isinstance(tool_name, str)
            and tool_name in AuthorizationAudit.VALID_TOOLS
        ):
            return tool_name

        return "UNKNOWN_TOOL"

    @staticmethod
    def _safe_employee_id(
        employee_id: Optional[str]
    ) -> Optional[str]:

        if not isinstance(employee_id, str):
            return None

        employee_id = employee_id.strip().upper()

        if re.fullmatch(r"EMP[0-9]{3,10}", employee_id):
            return employee_id

        return None

    @staticmethod
    def _safe_request_id(
        request_id: Optional[str]
    ) -> Optional[str]:

        if not isinstance(request_id, str):
            return None

        try:
            return str(UUID(request_id.strip()))
        except (ValueError, AttributeError):
            return None

    # ========================================================
    # IDENTIFY TARGET RESOURCE
    # ========================================================

    @staticmethod
    def _get_resource(
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> tuple[str, Optional[str]]:

        if request_id is not None:

            return (
                "LEAVE_REQUEST",
                AuthorizationAudit._safe_request_id(
                    request_id
                )
            )

        if employee_id is not None:

            return (
                "EMPLOYEE",
                AuthorizationAudit._safe_employee_id(
                    employee_id
                )
            )

        if manager_id is not None:

            return (
                "TEAM",
                AuthorizationAudit._safe_employee_id(
                    manager_id
                )
            )

        return "MCP_TOOL", None

    # ========================================================
    # CENTRAL AUDIT LOGGER
    # ========================================================

    @staticmethod
    def _write_audit_log(
        action: str,
        outcome: str,
        tool_name: str,
        reason_code: str,
        user: Optional[AuthenticatedUser] = None,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None,
        auth_source: str = "local"
    ) -> bool:

        if action not in AuthorizationAudit.VALID_ACTIONS:
            raise ValueError("Invalid audit action")

        if outcome not in AuthorizationAudit.VALID_OUTCOMES:
            raise ValueError("Invalid audit outcome")

        resource_type, resource_id = (
            AuthorizationAudit._get_resource(
                employee_id=employee_id,
                manager_id=manager_id,
                request_id=request_id
            )
        )

        safe_reason_codes = {
            "ACCESS_DENIED",
            "INVALID_SESSION",
            "INVALID_REMOTE_TOKEN",
            "ACTOR_IDENTITY_MISMATCH",
            "ACCESS_GRANTED"
        }

        details = {
            "tool_name": AuthorizationAudit._safe_tool_name(
                tool_name
            ),
            "reason_code": (
                reason_code
                if reason_code in safe_reason_codes
                else "ACCESS_DENIED"
            )
        }

        credential_id = None

        source = user.auth_source if user is not None else auth_source

        details["auth_source"] = (
            source if source in {"local", "keycloak"}
            else "unknown"
        )

        if user is not None:

            credential_id = user.credential_id

            if user.auth_source == "keycloak":
                if (
                    isinstance(user.external_identity_id, int)
                    and user.external_identity_id > 0
                ):
                    details["external_identity_id"] = (
                        user.external_identity_id
                    )

            details["actor_employee_id"] = (
                AuthorizationAudit._safe_employee_id(
                    user.employee_id
                )
            )

            details["actor_role"] = (
                user.role
                if user.role in AuthorizationService.VALID_ROLES
                else "UNKNOWN"
            )

        safe_employee_id = (
            AuthorizationAudit._safe_employee_id(
                employee_id
            )
        )

        safe_manager_id = (
            AuthorizationAudit._safe_employee_id(
                manager_id
            )
        )

        if safe_employee_id is not None:
            details["target_employee_id"] = safe_employee_id

        if safe_manager_id is not None:
            details["target_manager_id"] = safe_manager_id

        try:

            # Separate transaction ensures denial logs persist
            # independently of business operation transactions.

            with SessionLocal.begin() as db:

                AuditLogRepository.create(
                    db=db,
                    action=action,
                    outcome=outcome,
                    credential_id=credential_id,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    details=details
                )

            return True

        except Exception:

            # Do not expose database errors or sensitive
            # exception content to the MCP client.

            logger.error(
                "Authorization audit persistence failed: %s",
                action
            )

            return False

    # ========================================================
    # AUTHENTICATION FAILURE LOGGING
    # ========================================================

    @staticmethod
    def log_authentication_denied(
        tool_name: str,
        auth_source: str = "local"
    ) -> bool:

        return AuthorizationAudit._write_audit_log(
            action="AUTHENTICATION_DENIED",
            outcome="DENIED",
            tool_name=tool_name,
            reason_code=(
                "INVALID_REMOTE_TOKEN"
                if auth_source == "keycloak"
                else "INVALID_SESSION"
            ),
            auth_source=auth_source
        )

    # ========================================================
    # AUTHORIZATION FAILURE LOGGING
    # ========================================================

    @staticmethod
    def log_authorization_denied(
        user: AuthenticatedUser,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> bool:

        return AuthorizationAudit._write_audit_log(
            action="AUTHORIZATION_DENIED",
            outcome="DENIED",
            tool_name=tool_name,
            reason_code="ACCESS_DENIED",
            user=user,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id
        )

    # ========================================================
    # IDENTITY SPOOFING LOGGING
    # ========================================================

    @staticmethod
    def log_identity_spoofing(
        user: AuthenticatedUser,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> bool:

        return AuthorizationAudit._write_audit_log(
            action="IDENTITY_SPOOFING",
            outcome="DENIED",
            tool_name=tool_name,
            reason_code="ACTOR_IDENTITY_MISMATCH",
            user=user,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id
        )

    # ========================================================
    # SUCCESSFUL AUTHORIZATION LOGGING
    # ========================================================

    @staticmethod
    def log_authorization_granted(
        user: AuthenticatedUser,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> bool:

        return AuthorizationAudit._write_audit_log(
            action="AUTHORIZATION_GRANTED",
            outcome="SUCCESS",
            tool_name=tool_name,
            reason_code="ACCESS_GRANTED",
            user=user,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id
        )

    # ========================================================
    # DETECT ACTOR IDENTITY SPOOFING
    # ========================================================

    @staticmethod
    def _is_identity_spoofing(
        user: AuthenticatedUser,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None
    ) -> bool:

        claimed_actor = None

        if tool_name in {
            "apply_for_leave",
            "cancel_leave"
        }:

            claimed_actor = employee_id

        elif tool_name in {
            "approve_leave",
            "reject_leave"
        }:

            claimed_actor = manager_id

        if claimed_actor is None:
            return False

        try:

            normalized_actor = (
                AuthorizationService.normalize_employee_id(
                    claimed_actor
                )
            )

        except AuthorizationError:
            return False

        return normalized_actor != user.employee_id

    # ========================================================
    # CENTRAL AUTHENTICATION + AUTHORIZATION WRAPPER
    # ========================================================

    @staticmethod
    def authorize(
        access_token: str,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None,
        audit_success: bool = False
    ) -> AuthenticatedUser:

        # ----------------------------------------------------
        # 1. Authenticate the current user
        # ----------------------------------------------------

        try:

            user = AuthorizationService.get_authenticated_user(
                access_token
            )

        except AuthorizationError:

            AuthorizationAudit.log_authentication_denied(
                tool_name=tool_name
            )

            raise

        # ----------------------------------------------------
        # 2. Validate role, permissions and resource ownership
        # ----------------------------------------------------

        try:

            AuthorizationService.authorize_tool(
                user=user,
                tool_name=tool_name,
                employee_id=employee_id,
                manager_id=manager_id,
                request_id=request_id
            )

        except AuthorizationError:

            if AuthorizationAudit._is_identity_spoofing(
                user=user,
                tool_name=tool_name,
                employee_id=employee_id,
                manager_id=manager_id
            ):

                AuthorizationAudit.log_identity_spoofing(
                    user=user,
                    tool_name=tool_name,
                    employee_id=employee_id,
                    manager_id=manager_id,
                    request_id=request_id
                )

            else:

                AuthorizationAudit.log_authorization_denied(
                    user=user,
                    tool_name=tool_name,
                    employee_id=employee_id,
                    manager_id=manager_id,
                    request_id=request_id
                )

            # Always deny access even if audit logging fails.

            raise

        # ----------------------------------------------------
        # 3. Optionally audit successful authorization
        # ----------------------------------------------------

        if audit_success:

            logged = (
                AuthorizationAudit.log_authorization_granted(
                    user=user,
                    tool_name=tool_name,
                    employee_id=employee_id,
                    manager_id=manager_id,
                    request_id=request_id
                )
            )

            if not logged:
                raise AuthorizationError(
                    "Required security audit unavailable"
                )

        # ----------------------------------------------------
        # 4. Return trusted authenticated identity
        # ----------------------------------------------------

        return user
