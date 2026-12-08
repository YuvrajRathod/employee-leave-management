
import os
import json
import stat
import tempfile
import fcntl

from pathlib import Path
from contextlib import contextmanager
from typing import Optional

from src.auth_service import AuthService


class SessionManager:

    # ========================================================
    # SESSION CONFIGURATION
    # ========================================================

    SESSION_DIR = (
        Path.home()
        / ".employee-leave-management"
    )

    SESSION_FILE = SESSION_DIR / "session.json"
    LOCK_FILE = SESSION_DIR / "session.lock"

    # ========================================================
    # SECURE DIRECTORY
    # ========================================================

    @classmethod
    def _ensure_session_directory(cls) -> None:

        cls.SESSION_DIR.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True
        )

        directory_stat = cls.SESSION_DIR.lstat()

        if not stat.S_ISDIR(directory_stat.st_mode):
            raise PermissionError(
                "Invalid session directory"
            )

        if directory_stat.st_uid != os.getuid():
            raise PermissionError(
                "Invalid session directory owner"
            )

        cls.SESSION_DIR.chmod(0o700)

    # ========================================================
    # PROCESS LOCK
    # ========================================================

    @classmethod
    @contextmanager
    def _session_lock(cls):

        cls._ensure_session_directory()

        fd = os.open(
            cls.LOCK_FILE,
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600
        )

        with os.fdopen(fd, "r+") as lock_file:

            file_stat = os.fstat(lock_file.fileno())

            if (
                not stat.S_ISREG(file_stat.st_mode)
                or file_stat.st_uid != os.getuid()
            ):
                raise PermissionError(
                    "Invalid session lock file"
                )

            os.fchmod(lock_file.fileno(), 0o600)

            fcntl.flock(
                lock_file.fileno(),
                fcntl.LOCK_EX
            )

            try:
                yield
            finally:
                fcntl.flock(
                    lock_file.fileno(),
                    fcntl.LOCK_UN
                )

    # ========================================================
    # SAVE SESSION
    # ========================================================

    @classmethod
    def _write_session(cls, session_data: dict) -> None:

        cls._ensure_session_directory()

        temporary_path = None

        try:

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=cls.SESSION_DIR,
                prefix=".session-",
                delete=False
            ) as temporary_file:

                temporary_path = Path(
                    temporary_file.name
                )

                os.fchmod(
                    temporary_file.fileno(),
                    0o600
                )

                json.dump(
                    session_data,
                    temporary_file
                )

                temporary_file.flush()

                os.fsync(
                    temporary_file.fileno()
                )

            os.replace(
                temporary_path,
                cls.SESSION_FILE
            )

        finally:

            if temporary_path is not None:
                temporary_path.unlink(
                    missing_ok=True
                )

    @classmethod
    def save_session(cls, auth_data: dict) -> None:

        access_token = auth_data.get("access_token")
        refresh_token = auth_data.get("refresh_token")
        session_id = auth_data.get("session_id")

        if not all(
            isinstance(value, str) and value
            for value in [
                access_token,
                refresh_token,
                session_id
            ]
        ):
            raise ValueError(
                "Invalid authentication session data"
            )

        session_data = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "session_id": session_id
        }

        with cls._session_lock():

            cls._write_session(session_data)

    # ========================================================
    # LOAD SESSION
    # ========================================================

    @classmethod
    def _read_session(cls) -> Optional[dict]:

        try:

            fd = os.open(
                cls.SESSION_FILE,
                os.O_RDONLY | os.O_NOFOLLOW
            )

        except FileNotFoundError:
            return None

        with os.fdopen(
            fd,
            "r",
            encoding="utf-8"
        ) as session_file:

            file_stat = os.fstat(
                session_file.fileno()
            )

            if not stat.S_ISREG(file_stat.st_mode):
                raise PermissionError(
                    "Invalid session file"
                )

            if file_stat.st_uid != os.getuid():
                raise PermissionError(
                    "Invalid session file owner"
                )

            if stat.S_IMODE(file_stat.st_mode) != 0o600:
                raise PermissionError(
                    "Insecure session file permissions"
                )

            try:
                session_data = json.load(session_file)
            except (ValueError, UnicodeError):
                return None

        if not isinstance(session_data, dict):
            return None

        required_fields = {
            "access_token",
            "refresh_token",
            "session_id"
        }

        if not required_fields.issubset(session_data):
            return None

        if not all(
            isinstance(session_data[field], str)
            and session_data[field]
            for field in required_fields
        ):
            return None

        return session_data

    # ========================================================
    # CLEAR LOCAL SESSION
    # ========================================================

    @classmethod
    def _clear_session(cls) -> None:

        cls.SESSION_FILE.unlink(
            missing_ok=True
        )

    @classmethod
    def clear_session(cls) -> None:

        with cls._session_lock():

            cls._clear_session()

    # ========================================================
    # ACCESS TOKEN VALIDATION AND REFRESH
    # ========================================================

    @classmethod
    def _get_valid_access_token(cls) -> Optional[str]:

        session_data = cls._read_session()

        if session_data is None:
            return None

        access_token = session_data["access_token"]

        # Check whether the existing access token is valid.

        authentication = AuthService.authenticate(
            access_token
        )

        if authentication["success"]:
            return access_token

        # Attempt refresh when access token is no longer valid.

        refresh_result = AuthService.refresh_access_token(
            session_data["refresh_token"]
        )

        if not refresh_result["success"]:

            cls._clear_session()

            return None

        refreshed_data = refresh_result["data"]

        updated_session = {
            "access_token": refreshed_data["access_token"],
            "refresh_token": refreshed_data["refresh_token"],
            "session_id": refreshed_data["session_id"]
        }

        # Save both tokens because refresh tokens are rotated.

        cls._write_session(updated_session)

        return updated_session["access_token"]

    @classmethod
    def get_valid_access_token(cls) -> Optional[str]:

        with cls._session_lock():

            return cls._get_valid_access_token()

    # ========================================================
    # REQUIRE AUTHENTICATED SESSION
    # ========================================================

    @classmethod
    def require_access_token(cls) -> str:

        access_token = cls.get_valid_access_token()

        if access_token is None:

            raise PermissionError(
                "Authentication required. "
                "Please log in using the authentication CLI."
            )

        return access_token

    # ========================================================
    # GET CURRENT USER
    # ========================================================

    @classmethod
    def get_current_user(cls) -> dict:

        with cls._session_lock():

            access_token = cls._get_valid_access_token()

            if access_token is None:

                return {
                    "success": False,
                    "message": "No active login session"
                }

            return AuthService.get_current_user(
                access_token
            )

    # ========================================================
    # SESSION STATUS
    # ========================================================

    @classmethod
    def is_logged_in(cls) -> bool:

        result = cls.get_current_user()

        return result["success"]

    # ========================================================
    # LOGOUT
    # ========================================================

    @classmethod
    def logout(cls) -> dict:

        with cls._session_lock():

            access_token = cls._get_valid_access_token()

            if access_token is None:

                cls._clear_session()

                return {
                    "success": True,
                    "message": "No active local session"
                }

            result = AuthService.logout(
                access_token
            )

            if result["success"]:

                cls._clear_session()

            return result
