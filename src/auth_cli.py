
import argparse
import sys

from getpass import getpass

from src.auth_service import AuthService
from src.session_manager import SessionManager


class AuthCLI:

    # ========================================================
    # DISPLAY HEADER
    # ========================================================

    @staticmethod
    def print_header():

        print("\n" + "=" * 60)
        print("EMPLOYEE LEAVE MANAGEMENT SYSTEM")
        print("=" * 60)

    # ========================================================
    # DISPLAY EMPLOYEE INFORMATION
    # ========================================================

    @staticmethod
    def display_employee(employee: dict):

        print("\nEmployee Information")
        print("-" * 60)

        print("Employee ID :", employee["employee_id"])
        print("Name        :", employee["name"])
        print("Email       :", employee["email"])
        print("Department  :", employee["department"])
        print("Designation :", employee["designation"])
        print("Role        :", employee["role"])
        print(
            "Manager ID  :",
            employee.get("manager_id") or "Not assigned"
        )

        print("-" * 60)

    # ========================================================
    # LOGIN
    # ========================================================

    @staticmethod
    def login() -> int:

        AuthCLI.print_header()

        print("\nLOGIN")

        # Check whether a local session already exists.

        current_user = SessionManager.get_current_user()

        if current_user["success"]:

            print("\nAn active login session already exists.")

            AuthCLI.display_employee(
                current_user["data"]
            )

            print(
                "\nPlease log out before switching accounts."
            )

            return 1

        # Read credentials directly from the terminal.

        email = input("\nEmail: ").strip().lower()

        if not email:
            print("\nEmail is required.")
            return 1

        password = getpass("Password: ")

        if not password:
            print("\nPassword is required.")
            return 1

        # Authenticate using the existing authentication service.

        result = AuthService.login(
            email=email,
            password=password
        )

        if not result["success"]:

            print("\nLogin failed.")
            print(result["message"])

            return 1

        auth_data = result["data"]

        # Save authentication tokens securely.

        try:

            SessionManager.save_session(auth_data)

        except Exception:

            # Revoke the newly created database session
            # if local session storage fails.

            try:
                AuthService.logout(
                    auth_data["access_token"]
                )
            except Exception:
                pass

            print("\nUnable to save the local session.")
            print(
                "Check session directory permissions."
            )

            return 1

        print("\nLogin successful.")

        AuthCLI.display_employee(
            auth_data["employee"]
        )

        print("\nSession stored successfully.")
        print("Access tokens will refresh automatically.")

        return 0

    # ========================================================
    # CURRENT LOGIN STATUS
    # ========================================================

    @staticmethod
    def status() -> int:

        AuthCLI.print_header()

        print("\nSESSION STATUS")

        result = SessionManager.get_current_user()

        if not result["success"]:

            print("\nStatus: NOT AUTHENTICATED")

            print(
                "\nUse the login command to authenticate."
            )

            return 1

        print("\nStatus: AUTHENTICATED")

        AuthCLI.display_employee(
            result["data"]
        )

        return 0

    # ========================================================
    # LOGOUT
    # ========================================================

    @staticmethod
    def logout() -> int:

        AuthCLI.print_header()

        print("\nLOGOUT")

        result = SessionManager.logout()

        if not result["success"]:

            print("\nLogout failed.")
            print(result["message"])

            return 1

        print("\n" + result["message"])
        print("No active local login session.")

        return 0

    # ========================================================
    # LOGOUT FROM ALL DEVICES
    # ========================================================

    @staticmethod
    def logout_all() -> int:

        AuthCLI.print_header()

        print("\nLOGOUT FROM ALL DEVICES")

        access_token = (
            SessionManager.get_valid_access_token()
        )

        if access_token is None:

            print("\nNo active login session.")

            return 1

        confirmation = input(
            "\nRevoke all your active sessions? (yes/no): "
        ).strip().lower()

        if confirmation != "yes":

            print("\nOperation cancelled.")

            return 0

        result = AuthService.logout_all_devices(
            access_token
        )

        if not result["success"]:

            print("\nOperation failed.")
            print(result["message"])

            return 1

        SessionManager.clear_session()

        print("\n" + result["message"])

        print(
            "Sessions revoked:",
            result["data"]["revoked_sessions"]
        )

        return 0

    # ========================================================
    # LIST ACTIVE SESSIONS
    # ========================================================

    @staticmethod
    def sessions() -> int:

        AuthCLI.print_header()

        print("\nACTIVE SESSIONS")

        access_token = (
            SessionManager.get_valid_access_token()
        )

        if access_token is None:

            print("\nAuthentication required.")

            return 1

        result = AuthService.get_active_sessions(
            access_token
        )

        if not result["success"]:

            print("\nUnable to retrieve active sessions.")
            print(result["message"])

            return 1

        sessions = result["data"]

        print("\nTotal active sessions:", len(sessions))

        for index, session in enumerate(
            sessions, start=1
        ):

            print("\n" + "-" * 60)

            print("Session      :", index)

            print(
                "Current      :",
                "Yes"
                if session["is_current_session"]
                else "No"
            )

            print("Created at   :", session["created_at"])
            print("Expires at   :", session["expires_at"])
            print("Last used at :", session["last_used_at"])

        print("-" * 60)

        return 0

    # ========================================================
    # CHANGE PASSWORD
    # ========================================================

    @staticmethod
    def change_password() -> int:

        AuthCLI.print_header()

        print("\nCHANGE PASSWORD")

        access_token = (
            SessionManager.get_valid_access_token()
        )

        if access_token is None:

            print("\nAuthentication required.")

            return 1

        current_password = getpass(
            "\nCurrent password: "
        )

        new_password = getpass(
            "New password: "
        )

        confirm_password = getpass(
            "Confirm new password: "
        )

        if new_password != confirm_password:

            print("\nPasswords do not match.")

            return 1

        if not 12 <= len(new_password) <= 128:

            print(
                "\nPassword must contain "
                "between 12 and 128 characters."
            )

            return 1

        result = AuthService.change_password(
            access_token=access_token,
            current_password=current_password,
            new_password=new_password
        )

        if not result["success"]:

            print("\nPassword change failed.")
            print(result["message"])

            return 1

        # Password change revokes all database sessions.

        SessionManager.clear_session()

        print("\nPassword changed successfully.")
        print("All previous sessions have been revoked.")
        print("Please log in using your new password.")

        return 0


# ============================================================
# COMMAND LINE ARGUMENT PARSER
# ============================================================

def main() -> int:

    parser = argparse.ArgumentParser(
        prog="employee-leave-auth",
        description=(
            "Authentication CLI for the "
            "Employee Leave Management MCP Server"
        )
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    commands = {
        "login": (
            AuthCLI.login,
            "Log in to your employee account"
        ),
        "status": (
            AuthCLI.status,
            "Display current authentication status"
        ),
        "logout": (
            AuthCLI.logout,
            "Log out of the current session"
        ),
        "logout-all": (
            AuthCLI.logout_all,
            "Revoke all active sessions"
        ),
        "sessions": (
            AuthCLI.sessions,
            "Display active authentication sessions"
        ),
        "change-password": (
            AuthCLI.change_password,
            "Change your account password"
        )
    }

    for command, (handler, description) in commands.items():

        command_parser = subparsers.add_parser(
            command,
            help=description
        )

        command_parser.set_defaults(
            handler=handler
        )

    args = parser.parse_args()

    try:

        return args.handler()

    except (KeyboardInterrupt, EOFError):

        print("\nOperation cancelled.")

        return 130

    except Exception:

        # Avoid exposing sensitive authentication
        # information or database exception details.

        print(
            "\nAuthentication operation failed. "
            "Check your database connection and configuration.",
            file=sys.stderr
        )

        return 1


if __name__ == "__main__":
    sys.exit(main())
