from mcp.server.auth.middleware.auth_context import (
    get_access_token
)

from src.authorization import (
    AuthenticatedUser,
    AuthorizationService,
    AuthorizationError
)

from src.remote_auth import (
    RemoteAuthService,
    RemoteAuthenticationError
)

from src.authorization_audit import AuthorizationAudit


class RemoteAuthorizationService:
    """Authorization for authenticated remote MCP requests."""

    @staticmethod
    def get_authenticated_user() -> AuthenticatedUser:

        access_token = get_access_token()

        if access_token is None:
            raise AuthorizationError(
                "Authentication required"
            )

        claims = access_token.claims

        if not isinstance(claims, dict):
            raise AuthorizationError(
                "Invalid authentication context"
            )

        issuer = claims.get("issuer")
        subject = access_token.subject

        if not issuer or not subject:
            raise AuthorizationError(
                "Invalid external identity"
            )

        # Retrieve current employee identity and permissions.
        try:
            auth_service = RemoteAuthService()

            employee = auth_service.get_employee_identity({
                "iss": issuer,
                "sub": subject
            })

        except RemoteAuthenticationError:
            raise AuthorizationError(
                "Employee identity is unauthorized"
            ) from None

        if (
            employee["employee_id"] != claims.get("employee_id")
            or employee["identity_id"] != claims.get("identity_id")
        ):
            raise AuthorizationError(
                "Employee identity has changed"
            )

        return AuthenticatedUser(
            employee_id=employee["employee_id"],
            name=employee["name"],
            email=employee["email"],
            role=employee["role"],
            department=employee["department"],
            manager_id=employee["manager_id"],
            credential_id=None,
            session_id=None,
            auth_source="keycloak",
            external_identity_id=employee["identity_id"],
            issuer=issuer,
            subject=subject
        )

    @classmethod
    def authorize(
        cls,
        tool_name: str,
        employee_id: str | None = None,
        manager_id: str | None = None,
        request_id: str | None = None,
        audit_success: bool = False
    ) -> AuthenticatedUser:

        # 1. Authenticate the remote user
        try:
            user = cls.get_authenticated_user()

        except AuthorizationError:

            AuthorizationAudit.log_authentication_denied(
                tool_name=tool_name,
                auth_source="keycloak"
            )

            raise

        # 2. Validate role, permissions and ownership
        try:

            AuthorizationService.authorize_tool(
                user=user,
                tool_name=tool_name,
                employee_id=employee_id,
                manager_id=manager_id,
                request_id=request_id
            )

        except AuthorizationError:

            # Detect actor identity spoofing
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

            # Deny access regardless of audit persistence.
            raise

        # 3. Audit successful authorization when required
        if audit_success:

            logged = AuthorizationAudit.log_authorization_granted(
                user=user,
                tool_name=tool_name,
                employee_id=employee_id,
                manager_id=manager_id,
                request_id=request_id
            )

            if not logged:
                raise AuthorizationError(
                    "Required security audit unavailable"
                )

        # 4. Return trusted authenticated employee
        return user