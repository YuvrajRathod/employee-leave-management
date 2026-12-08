
from datetime import date
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session, selectinload

from src.models import (
    Employee,
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    LeaveRequestDate,
    Holiday,
    LeavePolicy
)


# ============================================================
# EMPLOYEE REPOSITORY
# ============================================================

class EmployeeRepository:

    @staticmethod
    def get_by_id(
        db: Session,
        employee_id: str
    ) -> Optional[Employee]:

        return db.get(
            Employee,
            employee_id.strip().upper()
        )

    @staticmethod
    def get_all(db: Session) -> list[Employee]:

        statement = (
            select(Employee)
            .order_by(Employee.employee_id)
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_manager(
        db: Session,
        employee_id: str
    ) -> Optional[Employee]:

        employee = EmployeeRepository.get_by_id(
            db,
            employee_id
        )

        if employee is None or employee.manager_id is None:
            return None

        return EmployeeRepository.get_by_id(
            db,
            employee.manager_id
        )

    @staticmethod
    def get_team_members(
        db: Session,
        manager_id: str
    ) -> list[Employee]:

        statement = (
            select(Employee)
            .where(
                Employee.manager_id
                == manager_id.strip().upper(),
                Employee.is_active.is_(True)
            )
            .order_by(Employee.employee_id)
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def lock_employee(
        db: Session,
        employee_id: str
    ) -> Optional[Employee]:

        statement = (
            select(Employee)
            .where(
                Employee.employee_id
                == employee_id.strip().upper()
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return db.scalars(statement).one_or_none()


# ============================================================
# LEAVE TYPE REPOSITORY
# ============================================================

class LeaveTypeRepository:

    @staticmethod
    def get_by_code(
        db: Session,
        code: str
    ) -> Optional[LeaveType]:

        statement = (
            select(LeaveType)
            .where(
                LeaveType.code == code.strip().upper()
            )
        )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def get_by_id(
        db: Session,
        leave_type_id: int
    ) -> Optional[LeaveType]:

        return db.get(LeaveType, leave_type_id)

    @staticmethod
    def get_all(db: Session) -> list[LeaveType]:

        statement = (
            select(LeaveType)
            .where(LeaveType.is_active.is_(True))
            .order_by(LeaveType.leave_type_id)
        )

        return list(db.scalars(statement).all())


# ============================================================
# LEAVE BALANCE REPOSITORY
# ============================================================

class LeaveBalanceRepository:

    @staticmethod
    def get_balance(
        db: Session,
        employee_id: str,
        leave_type_id: int,
        year: int,
        lock: bool = False
    ) -> Optional[LeaveBalance]:

        statement = (
            select(LeaveBalance)
            .where(
                LeaveBalance.employee_id
                == employee_id.strip().upper(),
                LeaveBalance.leave_type_id == leave_type_id,
                LeaveBalance.year == year
            )
            .options(
                selectinload(LeaveBalance.leave_type)
            )
        )

        if lock:
            statement = (
                statement
                .with_for_update()
                .execution_options(populate_existing=True)
            )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def get_all_balances(
        db: Session,
        employee_id: str,
        year: int
    ) -> list[LeaveBalance]:

        statement = (
            select(LeaveBalance)
            .where(
                LeaveBalance.employee_id
                == employee_id.strip().upper(),
                LeaveBalance.year == year
            )
            .options(
                selectinload(LeaveBalance.leave_type)
            )
            .order_by(LeaveBalance.leave_type_id)
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_pending_days(
        db: Session,
        employee_id: str,
        leave_type_id: int,
        year: int
    ) -> int:

        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)

        statement = (
            select(func.count(LeaveRequestDate.id))
            .select_from(LeaveRequestDate)
            .join(
                LeaveRequest,
                LeaveRequestDate.request_id
                == LeaveRequest.request_id
            )
            .where(
                LeaveRequest.employee_id
                == employee_id.strip().upper(),
                LeaveRequest.leave_type_id == leave_type_id,
                LeaveRequest.status == "PENDING",
                LeaveRequestDate.leave_date >= start_date,
                LeaveRequestDate.leave_date <= end_date
            )
        )

        return db.scalar(statement) or 0

    @staticmethod
    def deduct_leave(
        db: Session,
        balance: LeaveBalance,
        days: int
    ) -> LeaveBalance:

        if days <= 0:
            raise ValueError(
                "Leave deduction must be positive"
            )

        if balance.remaining_days < days:
            raise ValueError(
                "Insufficient leave balance"
            )

        balance.used_days += days

        db.add(balance)
        db.flush()

        return balance

    @staticmethod
    def restore_leave(
        db: Session,
        balance: LeaveBalance,
        days: int
    ) -> LeaveBalance:

        if days <= 0:
            raise ValueError(
                "Leave restoration must be positive"
            )

        if balance.used_days < days:
            raise ValueError(
                "Cannot restore more than used leave"
            )

        balance.used_days -= days

        db.add(balance)
        db.flush()

        return balance


# ============================================================
# LEAVE REQUEST REPOSITORY
# ============================================================

class LeaveRequestRepository:

    @staticmethod
    def create(
        db: Session,
        employee_id: str,
        leave_type_id: int,
        leave_dates: list[date],
        reason: str
    ) -> LeaveRequest:

        leave_request = LeaveRequest(
            employee_id=employee_id.strip().upper(),
            leave_type_id=leave_type_id,
            reason=reason,
            status="PENDING",
            total_days=len(leave_dates)
        )

        leave_request.dates = [
            LeaveRequestDate(
                leave_date=leave_date
            )
            for leave_date in leave_dates
        ]

        db.add(leave_request)
        db.flush()

        return leave_request

    @staticmethod
    def get_by_id(
        db: Session,
        request_id: str,
        lock: bool = False
    ) -> Optional[LeaveRequest]:

        statement = (
            select(LeaveRequest)
            .where(
                LeaveRequest.request_id == request_id.strip()
            )
            .options(
                selectinload(LeaveRequest.employee),
                selectinload(LeaveRequest.leave_type),
                selectinload(LeaveRequest.dates),
                selectinload(LeaveRequest.reviewer)
            )
        )

        if lock:
            statement = (
                statement
                .with_for_update()
                .execution_options(populate_existing=True)
            )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def get_employee_requests(
        db: Session,
        employee_id: str,
        status: Optional[str] = None
    ) -> list[LeaveRequest]:

        statement = (
            select(LeaveRequest)
            .where(
                LeaveRequest.employee_id
                == employee_id.strip().upper()
            )
            .options(
                selectinload(LeaveRequest.employee),
                selectinload(LeaveRequest.leave_type),
                selectinload(LeaveRequest.dates),
                selectinload(LeaveRequest.reviewer)
            )
            .order_by(LeaveRequest.applied_on.desc())
        )

        if status is not None:
            statement = statement.where(
                LeaveRequest.status
                == status.strip().upper()
            )

        return list(db.scalars(statement).all())

    # ========================================================
    # UPDATED: MANAGER AND ADMIN PENDING APPROVALS
    # ========================================================

    @staticmethod
    def get_pending_requests(
        db: Session,
        manager_id: Optional[str] = None
    ) -> list[LeaveRequest]:

        statement = (
            select(LeaveRequest)
            .join(
                Employee,
                LeaveRequest.employee_id
                == Employee.employee_id
            )
            .where(
                LeaveRequest.status == "PENDING"
            )
            .options(
                selectinload(LeaveRequest.employee),
                selectinload(LeaveRequest.leave_type),
                selectinload(LeaveRequest.dates),
                selectinload(LeaveRequest.reviewer)
            )
            .order_by(LeaveRequest.applied_on.asc())
        )

        # Manager: retrieve direct reports' pending requests.
        # Admin: None retrieves all pending requests.
        # Authorization must be enforced by the caller.

        if manager_id is not None:

            statement = statement.where(
                Employee.manager_id
                == manager_id.strip().upper()
            )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_conflicting_dates(
        db: Session,
        employee_id: str,
        leave_dates: list[date]
    ) -> list[date]:

        if not leave_dates:
            return []

        statement = (
            select(LeaveRequestDate.leave_date)
            .join(
                LeaveRequest,
                LeaveRequestDate.request_id
                == LeaveRequest.request_id
            )
            .where(
                LeaveRequest.employee_id
                == employee_id.strip().upper(),
                LeaveRequest.status.in_([
                    "PENDING",
                    "APPROVED"
                ]),
                LeaveRequestDate.leave_date.in_(leave_dates)
            )
            .distinct()
            .order_by(LeaveRequestDate.leave_date)
        )

        return list(db.scalars(statement).all())

    @staticmethod
    def get_status_counts(
        db: Session,
        employee_id: str
    ) -> dict:

        counts = {
            "PENDING": 0,
            "APPROVED": 0,
            "REJECTED": 0,
            "CANCELLED": 0
        }

        statement = (
            select(
                LeaveRequest.status,
                func.count(LeaveRequest.request_id)
            )
            .where(
                LeaveRequest.employee_id
                == employee_id.strip().upper()
            )
            .group_by(LeaveRequest.status)
        )

        for status, count in db.execute(statement).all():
            counts[status] = count

        return counts

    @staticmethod
    def save(
        db: Session,
        leave_request: LeaveRequest
    ) -> LeaveRequest:

        db.add(leave_request)
        db.flush()

        return leave_request


# ============================================================
# HOLIDAY REPOSITORY
# ============================================================

class HolidayRepository:

    @staticmethod
    def get_by_date(
        db: Session,
        holiday_date: date
    ) -> Optional[Holiday]:

        return db.get(Holiday, holiday_date)

    @staticmethod
    def get_holidays(
        db: Session,
        year: int,
        optional: Optional[bool] = None
    ) -> list[Holiday]:

        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)

        statement = (
            select(Holiday)
            .where(
                Holiday.holiday_date >= start_date,
                Holiday.holiday_date <= end_date
            )
            .order_by(Holiday.holiday_date)
        )

        if optional is not None:
            statement = statement.where(
                Holiday.is_optional.is_(optional)
            )

        return list(db.scalars(statement).all())


# ============================================================
# LEAVE POLICY REPOSITORY
# ============================================================

class LeavePolicyRepository:

    @staticmethod
    def get_by_leave_type(
        db: Session,
        leave_type_id: int
    ) -> Optional[LeavePolicy]:

        statement = (
            select(LeavePolicy)
            .where(
                LeavePolicy.leave_type_id == leave_type_id
            )
            .options(
                selectinload(LeavePolicy.leave_type)
            )
        )

        return db.scalars(statement).one_or_none()

    @staticmethod
    def get_all(
        db: Session
    ) -> list[LeavePolicy]:

        statement = (
            select(LeavePolicy)
            .options(
                selectinload(LeavePolicy.leave_type)
            )
            .order_by(LeavePolicy.policy_id)
        )

        return list(db.scalars(statement).all())
