
import logging

from typing import Callable, Optional

from src.session_manager import SessionManager

from src.authorization import (
    AuthorizationService,
    AuthorizationError,
    AuthenticatedUser
)

from src.authorization_audit import AuthorizationAudit


logger = logging.getLogger(__name__)


class SecureToolExecutor:

    # ========================================================
    # TOOL CLASSIFICATION
    # ========================================================

    MUTATING_TOOLS = frozenset({
        "apply_for_leave",
        "approve_leave",
        "reject_leave",
        "cancel_leave"
    })

    VALID_TOOLS = (
        AuthorizationService.COMMON_PERMISSIONS
        | AuthorizationService.MANAGEMENT_PERMISSIONS
    )

    # ========================================================
    # STANDARD ERROR RESPONSE
    # ========================================================

    @staticmethod
    def _error(message: str) -> dict:

        return {
            "success": False,
            "message": message
        }

    # ========================================================
    # AUTHENTICATE AND AUTHORIZE
    # ========================================================

    @classmethod
    def authorize(
        cls,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> AuthenticatedUser:

        # Retrieve token from trusted local storage.

        access_token = (
            SessionManager.get_valid_access_token()
        )

        if access_token is None:

            AuthorizationAudit.log_authentication_denied(
                tool_name=tool_name
            )

            raise AuthorizationError(
                "Authentication required. "
                "Please log in using the authentication CLI."
            )

        # Validate identity, permissions and resource ownership.
        # Require an authorization audit for write operations.

        return AuthorizationAudit.authorize(
            access_token=access_token,
            tool_name=tool_name,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id,
            audit_success=(
                tool_name in cls.MUTATING_TOOLS
            )
        )

    # ========================================================
    # FILTER EMPLOYEE RECORDS
    # ========================================================

    @staticmethod
    def _filter_employee_response(
        user: AuthenticatedUser,
        tool_name: str,
        response: dict
    ) -> dict:

        if not response.get("success"):
            return response

        if tool_name not in {
            "get_all_employees",
            "search_employees"
        }:
            return response

        records = response.get("data")

        if not isinstance(records, list):

            return {
                "success": False,
                "message": "Unable to retrieve employee records"
            }

        filtered_records = (
            AuthorizationService.filter_employee_records(
                user=user,
                employees=records
            )
        )

        # Managers can list their direct reports.
        # Search operations can also include their own record.

        if (
            user.role == "MANAGER"
            and tool_name == "get_all_employees"
        ):

            filtered_records = [
                employee
                for employee in filtered_records
                if employee["employee_id"]
                != user.employee_id
            ]

        # Rebuild the response to avoid leaking unrestricted
        # employee counts through the original message.

        return {
            "success": True,
            "message": (
                f"{len(filtered_records)} "
                "employee record(s) found"
            ),
            "data": filtered_records
        }

    # ========================================================
    # CENTRALIZED SECURE TOOL EXECUTION
    # ========================================================

    @classmethod
    def execute(
        cls,
        tool_name: str,
        operation: Callable[[AuthenticatedUser], dict],
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> dict:

        try:

            # Step 1: Authenticate and authorize the caller.

            user = cls.authorize(
                tool_name=tool_name,
                employee_id=employee_id,
                manager_id=manager_id,
                request_id=request_id
            )

            # Step 2: Reject unregistered tools.

            if tool_name not in cls.VALID_TOOLS:

                raise AuthorizationError(
                    "Tool access denied"
                )

            # Step 3: Execute the authorized operation.

            response = operation(user)

            if not isinstance(response, dict):

                return cls._error(
                    "Invalid service response"
                )

            # Step 4: Apply employee-level response filtering.

            response = cls._filter_employee_response(
                user=user,
                tool_name=tool_name,
                response=response
            )

            # Step 5: Return the authorized response.

            return response

        except AuthorizationError:

            return cls._error(
                "Access denied. Authentication or "
                "additional permissions may be required."
            )

        except PermissionError:

            return cls._error(
                "Unable to access the authentication session."
            )

        except Exception:

            # Do not log raw exception messages, tokens,
            # passwords or sensitive tool arguments.

            safe_tool_name = (
                tool_name
                if tool_name in cls.VALID_TOOLS
                else "UNKNOWN_TOOL"
            )

            logger.error(
                "Secure execution failed for tool: %s",
                safe_tool_name
            )

            return cls._error(
                "Unable to complete the requested operation."
            )
