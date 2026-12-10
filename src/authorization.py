
from dataclasses import dataclass
from typing import Optional

from src.database import SessionLocal
from src.auth_service import AuthService
from src.repository import (
    EmployeeRepository,
    LeaveRequestRepository
)


class AuthorizationError(PermissionError):
    """Raised when a user is not authorized."""

    pass


@dataclass(frozen=True)
class AuthenticatedUser:
    """Authenticated employee identity for local and remote access."""

    employee_id: str
    name: str
    email: str
    role: str
    department: str
    manager_id: Optional[str]

    # Local STDIO authentication
    credential_id: Optional[int] = None
    session_id: Optional[str] = None

    # Authentication source
    auth_source: str = "local"

    # Remote OAuth authentication
    external_identity_id: Optional[int] = None
    issuer: Optional[str] = None
    subject: Optional[str] = None


class AuthorizationService:

    # ========================================================
    # ROLE DEFINITIONS
    # ========================================================

    EMPLOYEE = "EMPLOYEE"
    MANAGER = "MANAGER"
    ADMIN = "ADMIN"

    VALID_ROLES = {
        EMPLOYEE,
        MANAGER,
        ADMIN
    }

    # ========================================================
    # PERMISSION DEFINITIONS
    # ========================================================

    COMMON_PERMISSIONS = frozenset({
        "get_employee_details",
        "search_employees",
        "get_reporting_manager",
        "get_leave_types",
        "check_leave_balance",
        "validate_leave_dates",
        "apply_for_leave",
        "track_leave_request",
        "cancel_leave",
        "get_leave_history",
        "get_leave_requests",
        "get_leave_summary",
        "get_holidays",
        "get_optional_holidays",
        "get_leave_policy",
        "greet_employee"
    })

    MANAGEMENT_PERMISSIONS = frozenset({
        "get_all_employees",
        "get_team_members",
        "approve_leave",
        "reject_leave",
        "get_pending_approvals"
    })

    ROLE_PERMISSIONS = {
        EMPLOYEE: COMMON_PERMISSIONS,

        MANAGER: (
            COMMON_PERMISSIONS
            | MANAGEMENT_PERMISSIONS
        ),

        ADMIN: (
            COMMON_PERMISSIONS
            | MANAGEMENT_PERMISSIONS
        )
    }

    # ========================================================
    # AUTHENTICATION CONTEXT
    # ========================================================

    @staticmethod
    def get_authenticated_user(
        access_token: str
    ) -> AuthenticatedUser:

        result = AuthService.authenticate(access_token)

        if not result["success"]:
            raise AuthorizationError(
                "Authentication required or session invalid"
            )

        data = result["data"]
        employee = data["employee"]

        role = employee["role"]

        if role not in AuthorizationService.VALID_ROLES:
            raise AuthorizationError("Invalid user role")

        return AuthenticatedUser(
            employee_id=employee["employee_id"],
            name=employee["name"],
            email=employee["email"],
            role=role,
            department=employee["department"],
            manager_id=employee["manager_id"],
            credential_id=data["credential_id"],
            session_id=data["session_id"]
        )

    # ========================================================
    # ROLE VALIDATION
    # ========================================================

    @staticmethod
    def has_role(
        user: AuthenticatedUser,
        *allowed_roles: str
    ) -> bool:

        return (
            user.role in AuthorizationService.VALID_ROLES
            and user.role in allowed_roles
        )

    @staticmethod
    def require_role(
        user: AuthenticatedUser,
        *allowed_roles: str
    ) -> None:

        if not AuthorizationService.has_role(
            user,
            *allowed_roles
        ):
            raise AuthorizationError(
                "Your role does not permit this operation"
            )

    # ========================================================
    # TOOL PERMISSION VALIDATION
    # ========================================================

    @staticmethod
    def has_permission(
        user: AuthenticatedUser,
        permission: str
    ) -> bool:

        permissions = (
            AuthorizationService.ROLE_PERMISSIONS.get(
                user.role,
                frozenset()
            )
        )

        return permission in permissions

    @staticmethod
    def require_permission(
        user: AuthenticatedUser,
        permission: str
    ) -> None:

        if not AuthorizationService.has_permission(
            user,
            permission
        ):
            raise AuthorizationError(
                f"Permission denied: {permission}"
            )

    @staticmethod
    def get_permissions(
        user: AuthenticatedUser
    ) -> list[str]:

        return sorted(
            AuthorizationService.ROLE_PERMISSIONS.get(
                user.role,
                frozenset()
            )
        )

    # ========================================================
    # EMPLOYEE ID NORMALIZATION
    # ========================================================

    @staticmethod
    def normalize_employee_id(
        employee_id: str
    ) -> str:

        if not isinstance(employee_id, str):
            raise AuthorizationError(
                "Invalid employee ID"
            )

        employee_id = employee_id.strip().upper()

        if not employee_id:
            raise AuthorizationError(
                "Employee ID is required"
            )

        return employee_id

    # ========================================================
    # OWNERSHIP VALIDATION
    # ========================================================

    @staticmethod
    def is_self(
        user: AuthenticatedUser,
        employee_id: str
    ) -> bool:

        employee_id = (
            AuthorizationService.normalize_employee_id(
                employee_id
            )
        )

        return user.employee_id == employee_id

    @staticmethod
    def require_self(
        user: AuthenticatedUser,
        employee_id: str
    ) -> None:

        AuthorizationService.require_role(
            user,
            "EMPLOYEE",
            "MANAGER",
            "ADMIN"
        )

        if not AuthorizationService.is_self(
            user,
            employee_id
        ):
            raise AuthorizationError(
                "You can perform this operation "
                "only for your own account"
            )

    # ========================================================
    # REPORTING HIERARCHY VALIDATION
    # ========================================================

    @staticmethod
    def is_direct_report(
        user: AuthenticatedUser,
        employee_id: str
    ) -> bool:

        if user.role not in {"MANAGER", "ADMIN"}:
            return False

        employee_id = (
            AuthorizationService.normalize_employee_id(
                employee_id
            )
        )

        with SessionLocal() as db:

            employee = EmployeeRepository.get_by_id(
                db,
                employee_id
            )

            return (
                employee is not None
                and employee.is_active
                and employee.employee_id != user.employee_id
                and employee.manager_id == user.employee_id
            )

    # ========================================================
    # EMPLOYEE RECORD ACCESS
    # ========================================================

    @staticmethod
    def can_access_employee(
        user: AuthenticatedUser,
        employee_id: str
    ) -> bool:

        employee_id = (
            AuthorizationService.normalize_employee_id(
                employee_id
            )
        )

        if user.role not in AuthorizationService.VALID_ROLES:
            return False

        with SessionLocal() as db:

            employee = EmployeeRepository.get_by_id(
                db,
                employee_id
            )

            if employee is None or not employee.is_active:
                return False

            if user.employee_id == employee_id:
                return True

            if user.role == "ADMIN":
                return True

            if user.role == "MANAGER":
                return employee.manager_id == user.employee_id

            return False

    @staticmethod
    def require_employee_access(
        user: AuthenticatedUser,
        employee_id: str
    ) -> None:

        if not AuthorizationService.can_access_employee(
            user,
            employee_id
        ):
            raise AuthorizationError(
                "You are not authorized to access "
                "this employee's records"
            )

    # ========================================================
    # TEAM ACCESS VALIDATION
    # ========================================================

    @staticmethod
    def require_team_access(
        user: AuthenticatedUser,
        manager_id: str
    ) -> None:

        AuthorizationService.require_role(
            user,
            "MANAGER",
            "ADMIN"
        )

        manager_id = (
            AuthorizationService.normalize_employee_id(
                manager_id
            )
        )

        if (
            user.role != "ADMIN"
            and user.employee_id != manager_id
        ):
            raise AuthorizationError(
                "You can access only your own team"
            )

        with SessionLocal() as db:

            manager = EmployeeRepository.get_by_id(
                db,
                manager_id
            )

            if (
                manager is None
                or not manager.is_active
                or manager.role not in {"MANAGER", "ADMIN"}
            ):
                raise AuthorizationError(
                    "Team access denied"
                )

    # ========================================================
    # LEAVE REQUEST OWNERSHIP
    # ========================================================

    @staticmethod
    def get_request_owner(
        request_id: str
    ) -> str:

        if not isinstance(request_id, str):
            raise AuthorizationError(
                "Leave request unavailable or access denied"
            )

        request_id = request_id.strip()

        if not request_id:
            raise AuthorizationError(
                "Leave request unavailable or access denied"
            )

        with SessionLocal() as db:

            leave_request = LeaveRequestRepository.get_by_id(
                db,
                request_id
            )

            if leave_request is None:
                raise AuthorizationError(
                    "Leave request unavailable or access denied"
                )

            return leave_request.employee_id

    # ========================================================
    # LEAVE REQUEST READ ACCESS
    # ========================================================

    @staticmethod
    def require_request_access(
        user: AuthenticatedUser,
        request_id: str
    ) -> None:

        owner_id = AuthorizationService.get_request_owner(
            request_id
        )

        if not AuthorizationService.can_access_employee(
            user,
            owner_id
        ):
            raise AuthorizationError(
                "Leave request unavailable or access denied"
            )

    # ========================================================
    # LEAVE APPROVAL / REJECTION AUTHORIZATION
    # ========================================================

    @staticmethod
    def require_review_access(
        user: AuthenticatedUser,
        request_id: str
    ) -> None:

        AuthorizationService.require_role(
            user,
            "MANAGER",
            "ADMIN"
        )

        owner_id = AuthorizationService.get_request_owner(
            request_id
        )

        # Prevent self-approval and self-rejection.

        if owner_id == user.employee_id:
            raise AuthorizationError(
                "You cannot review your own leave request"
            )

        if not AuthorizationService.can_access_employee(
            user,
            owner_id
        ):
            raise AuthorizationError(
                "Leave request unavailable or access denied"
            )

    # ========================================================
    # LEAVE CANCELLATION AUTHORIZATION
    # ========================================================

    @staticmethod
    def require_cancel_access(
        user: AuthenticatedUser,
        request_id: str
    ) -> None:

        owner_id = AuthorizationService.get_request_owner(
            request_id
        )

        AuthorizationService.require_self(
            user,
            owner_id
        )

    # ========================================================
    # AUTHORIZED EMPLOYEE SCOPE
    # ========================================================

    @staticmethod
    def get_accessible_employee_ids(
        user: AuthenticatedUser
    ) -> set[str]:

        AuthorizationService.require_role(
            user,
            "EMPLOYEE",
            "MANAGER",
            "ADMIN"
        )

        with SessionLocal() as db:

            current_employee = EmployeeRepository.get_by_id(
                db,
                user.employee_id
            )

            if (
                current_employee is None
                or not current_employee.is_active
            ):
                raise AuthorizationError(
                    "Employee account unavailable"
                )

            if user.role == "ADMIN":

                employees = EmployeeRepository.get_all(db)

                return {
                    employee.employee_id
                    for employee in employees
                    if employee.is_active
                }

            if user.role == "MANAGER":

                team_members = (
                    EmployeeRepository.get_team_members(
                        db,
                        user.employee_id
                    )
                )

                return {
                    user.employee_id,
                    *(
                        employee.employee_id
                        for employee in team_members
                        if employee.is_active
                    )
                }

            return {user.employee_id}

    # ========================================================
    # FILTER EMPLOYEE RESULTS
    # ========================================================

    @staticmethod
    def filter_employee_records(
        user: AuthenticatedUser,
        employees: list[dict]
    ) -> list[dict]:

        accessible_ids = (
            AuthorizationService.get_accessible_employee_ids(
                user
            )
        )

        return [
            employee
            for employee in employees
            if employee.get("employee_id") in accessible_ids
        ]

    # ========================================================
    # PREVENT IDENTITY SPOOFING
    # ========================================================

    @staticmethod
    def require_actor_identity(
        user: AuthenticatedUser,
        claimed_employee_id: str
    ) -> None:

        claimed_employee_id = (
            AuthorizationService.normalize_employee_id(
                claimed_employee_id
            )
        )

        if user.employee_id != claimed_employee_id:
            raise AuthorizationError(
                "Authenticated identity does not match "
                "the claimed actor identity"
            )

    # ========================================================
    # CENTRAL TOOL AUTHORIZATION
    # ========================================================

    @staticmethod
    def authorize_tool(
        user: AuthenticatedUser,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> None:

        # Every operation must have an explicit permission.

        AuthorizationService.require_permission(
            user,
            tool_name
        )

        # ----------------------------------------------------
        # Company-wide information
        # ----------------------------------------------------

        if tool_name in {
            "get_leave_types",
            "validate_leave_dates",
            "get_holidays",
            "get_optional_holidays",
            "get_leave_policy"
        }:
            return

        # ----------------------------------------------------
        # Employee-specific read operations
        # ----------------------------------------------------

        if tool_name in {
            "get_employee_details",
            "get_reporting_manager",
            "check_leave_balance",
            "get_leave_history",
            "get_leave_requests",
            "get_leave_summary",
            "greet_employee"
        }:

            if employee_id is None:
                raise AuthorizationError(
                    "Employee ID is required"
                )

            AuthorizationService.require_employee_access(
                user,
                employee_id
            )

            return

        # ----------------------------------------------------
        # Employee search and listing
        # ----------------------------------------------------

        if tool_name in {
            "get_all_employees",
            "search_employees"
        }:

            # Returned records must additionally be filtered
            # using filter_employee_records().

            return

        # ----------------------------------------------------
        # Team and pending approval access
        # ----------------------------------------------------

        if tool_name in {
            "get_team_members",
            "get_pending_approvals"
        }:

            if (
                tool_name == "get_pending_approvals"
                and user.role == "ADMIN"
                and manager_id is None
            ):
                return

            if manager_id is None:
                raise AuthorizationError(
                    "Manager ID is required"
                )

            AuthorizationService.require_team_access(
                user,
                manager_id
            )

            return

        # ----------------------------------------------------
        # Apply leave only for authenticated employee
        # ----------------------------------------------------

        if tool_name == "apply_for_leave":

            if employee_id is None:
                raise AuthorizationError(
                    "Employee ID is required"
                )

            AuthorizationService.require_self(
                user,
                employee_id
            )

            return

        # ----------------------------------------------------
        # Track leave request
        # ----------------------------------------------------

        if tool_name == "track_leave_request":

            if request_id is None:
                raise AuthorizationError(
                    "Request ID is required"
                )

            AuthorizationService.require_request_access(
                user,
                request_id
            )

            return

        # ----------------------------------------------------
        # Approve or reject leave
        # ----------------------------------------------------

        if tool_name in {
            "approve_leave",
            "reject_leave"
        }:

            if request_id is None:
                raise AuthorizationError(
                    "Request ID is required"
                )

            if manager_id is None:
                raise AuthorizationError(
                    "Manager ID is required"
                )

            AuthorizationService.require_actor_identity(
                user,
                manager_id
            )

            AuthorizationService.require_review_access(
                user,
                request_id
            )

            return

        # ----------------------------------------------------
        # Cancel own leave request
        # ----------------------------------------------------

        if tool_name == "cancel_leave":

            if request_id is None:
                raise AuthorizationError(
                    "Request ID is required"
                )

            if employee_id is None:
                raise AuthorizationError(
                    "Employee ID is required"
                )

            AuthorizationService.require_actor_identity(
                user,
                employee_id
            )

            AuthorizationService.require_cancel_access(
                user,
                request_id
            )

            return

        # ----------------------------------------------------
        # DEFAULT DENY
        # ----------------------------------------------------

        raise AuthorizationError(
            "Operation is not explicitly authorized"
        )
