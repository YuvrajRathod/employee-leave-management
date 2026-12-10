import asyncio
import logging

from typing import Callable, Optional

from src.authorization import (
    AuthenticatedUser,
    AuthorizationError
)

from src.remote_authorization import (
    RemoteAuthorizationService
)

from src.secure_executor import SecureToolExecutor


logger = logging.getLogger(__name__)


class RemoteSecureToolExecutor:
    """Secure execution of remote MCP tools."""

    # ========================================================
    # REUSE EXISTING TOOL CLASSIFICATION
    # ========================================================

    MUTATING_TOOLS = SecureToolExecutor.MUTATING_TOOLS

    VALID_TOOLS = SecureToolExecutor.VALID_TOOLS

    # ========================================================
    # STANDARD ERROR RESPONSE
    # ========================================================

    @staticmethod
    def _error(message: str) -> dict:

        return SecureToolExecutor._error(message)

    # ========================================================
    # AUTHENTICATE AND AUTHORIZE REMOTE USER
    # ========================================================

    @classmethod
    def authorize(
        cls,
        tool_name: str,
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> AuthenticatedUser:

        return RemoteAuthorizationService.authorize(
            tool_name=tool_name,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id,
            audit_success=(
                tool_name in cls.MUTATING_TOOLS
            )
        )

    # ========================================================
    # SYNCHRONOUS SECURE EXECUTION
    # ========================================================

    @classmethod
    def _execute_sync(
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

            # Step 4: Reuse employee response filtering.

            response = (
                SecureToolExecutor._filter_employee_response(
                    user=user,
                    tool_name=tool_name,
                    response=response
                )
            )

            # Step 5: Return authorized response.

            return response

        except AuthorizationError:

            return cls._error(
                "Access denied. Authentication or "
                "additional permissions may be required."
            )

        except Exception:

            # Never expose raw exceptions, access tokens,
            # passwords or sensitive tool arguments.

            safe_tool_name = (
                tool_name
                if tool_name in cls.VALID_TOOLS
                else "UNKNOWN_TOOL"
            )

            logger.error(
                "Remote secure execution failed for tool: %s",
                safe_tool_name
            )

            return cls._error(
                "Unable to complete the requested operation."
            )

    # ========================================================
    # ASYNCHRONOUS REMOTE TOOL EXECUTION
    # ========================================================

    @classmethod
    async def execute(
        cls,
        tool_name: str,
        operation: Callable[[AuthenticatedUser], dict],
        employee_id: Optional[str] = None,
        manager_id: Optional[str] = None,
        request_id: Optional[str] = None
    ) -> dict:

        # Execute synchronous authorization, database queries
        # and business logic outside the MCP event loop.
        #
        # asyncio.to_thread propagates context variables,
        # including the MCP authentication context.

        return await asyncio.to_thread(
            cls._execute_sync,
            tool_name=tool_name,
            operation=operation,
            employee_id=employee_id,
            manager_id=manager_id,
            request_id=request_id
        )