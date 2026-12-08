
from datetime import date, datetime, timezone, timedelta
from collections import Counter
from typing import Optional
from zoneinfo import ZoneInfo

from src.database import SessionLocal

from src.repository import (
    EmployeeRepository,
    LeaveTypeRepository,
    LeaveBalanceRepository,
    LeaveRequestRepository,
    HolidayRepository,
    LeavePolicyRepository
)


class LeaveService:

    # ========================================================
    # COMMON HELPER METHODS
    # ========================================================

    @staticmethod
    def _today():
        return datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()

    @staticmethod
    def _success(message, data=None):
        return {
            "success": True,
            "message": message,
            "data": data
        }

    @staticmethod
    def _error(message):
        return {
            "success": False,
            "message": message
        }

    @staticmethod
    def _get_employee(db, employee_id, lock=False):

        employee_id = employee_id.strip().upper()

        if lock:
            employee = EmployeeRepository.lock_employee(
                db, employee_id
            )
        else:
            employee = EmployeeRepository.get_by_id(
                db, employee_id
            )

        if not employee:
            raise ValueError(
                f"Employee {employee_id} not found"
            )

        if not employee.is_active:
            raise ValueError("Employee is inactive")

        return employee

    @staticmethod
    def _get_leave_type(db, leave_code):

        leave_type = LeaveTypeRepository.get_by_code(
            db, leave_code
        )

        if not leave_type or not leave_type.is_active:
            raise ValueError(
                f"Invalid leave type: {leave_code}. "
                "Available types: CL, SL, FL, EL"
            )

        return leave_type

    @staticmethod
    def _employee_to_dict(employee):

        return {
            "employee_id": employee.employee_id,
            "name": employee.name,
            "email": employee.email,
            "department": employee.department,
            "designation": employee.designation,
            "role": employee.role,
            "manager_id": employee.manager_id,
            "is_active": employee.is_active
        }

    @staticmethod
    def _request_to_dict(request):

        return {
            "request_id": request.request_id,
            "employee_id": request.employee_id,
            "leave_type": request.leave_type.name,
            "leave_code": request.leave_type.code,
            "dates": sorted([
                item.leave_date.isoformat()
                for item in request.dates
            ]),
            "total_days": request.total_days,
            "reason": request.reason,
            "status": request.status,
            "applied_on": request.applied_on.isoformat(),
            "reviewed_by": request.reviewed_by,
            "reviewer_name": (
                request.reviewer.name
                if request.reviewer else None
            ),
            "reviewed_on": (
                request.reviewed_on.isoformat()
                if request.reviewed_on else None
            ),
            "rejection_reason": request.rejection_reason,
            "cancelled_on": (
                request.cancelled_on.isoformat()
                if request.cancelled_on else None
            ),
            "cancellation_reason": request.cancellation_reason
        }

    @staticmethod
    def _validate_year(year):

        if year is None:
            return LeaveService._today().year

        if not isinstance(year, int) or not 1 <= year <= 9998:
            raise ValueError("Invalid year")

        return year

    @staticmethod
    def _get_request(db, request_id, lock=False):

        request = LeaveRequestRepository.get_by_id(
            db, request_id.strip(), lock=lock
        )

        if not request:
            raise ValueError("Leave request not found")

        return request

    @staticmethod
    def _lock_request(db, request_id):

        # Always lock the employee before the request.
        # This maintains consistent lock ordering.

        request = LeaveService._get_request(
            db, request_id
        )

        LeaveService._get_employee(
            db, request.employee_id, lock=True
        )

        return LeaveService._get_request(
            db, request_id, lock=True
        )

    @staticmethod
    def _validate_manager(db, manager_id, request):

        manager = LeaveService._get_employee(
            db, manager_id
        )

        if manager.role not in ["MANAGER", "ADMIN"]:
            raise ValueError(
                "Only managers or admins can review leave"
            )

        if manager.employee_id == request.employee_id:
            raise ValueError(
                "Employees cannot review their own leave"
            )

        if manager.role != "ADMIN":

            employee = LeaveService._get_employee(
                db, request.employee_id
            )

            if employee.manager_id != manager.employee_id:
                raise ValueError(
                    "You are not the reporting manager "
                    "of this employee"
                )

        return manager

    @staticmethod
    def _balance_to_dict(db, balance):

        pending = LeaveBalanceRepository.get_pending_days(
            db,
            balance.employee_id,
            balance.leave_type_id,
            balance.year
        )

        return {
            "leave_type": balance.leave_type.name,
            "leave_code": balance.leave_type.code,
            "year": balance.year,
            "allocated": balance.total_days,
            "carried_forward": balance.carried_forward_days,
            "used": balance.used_days,
            "pending": pending,
            "available": balance.remaining_days - pending
        }

    @staticmethod
    def _policy_to_dict(policy):

        return {
            "leave_type": policy.leave_type.name,
            "leave_code": policy.leave_type.code,
            "annual_quota": policy.leave_type.annual_quota,
            "policy_details": policy.policy_details,
            "min_notice_days": policy.min_notice_days,
            "max_consecutive_days": policy.max_consecutive_days,
            "requires_approval": policy.requires_approval,
            "carry_forward_allowed": policy.carry_forward_allowed,
            "max_carry_forward_days": policy.max_carry_forward_days
        }

    # ========================================================
    # 1. GET EMPLOYEE DETAILS
    # ========================================================

    @staticmethod
    def get_employee_details(employee_id: str):

        try:
            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                data = LeaveService._employee_to_dict(
                    employee
                )

                manager = EmployeeRepository.get_manager(
                    db, employee.employee_id
                )

                data["manager_name"] = (
                    manager.name if manager else None
                )

                return LeaveService._success(
                    "Employee details retrieved", data
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 2. GET ALL EMPLOYEES
    # ========================================================

    @staticmethod
    def get_all_employees(
        department: Optional[str] = None,
        role: Optional[str] = None
    ):

        with SessionLocal() as db:

            employees = EmployeeRepository.get_all(db)

            employees = [
                employee for employee in employees
                if employee.is_active
            ]

            if department:
                employees = [
                    employee for employee in employees
                    if employee.department.lower()
                    == department.strip().lower()
                ]

            if role:
                employees = [
                    employee for employee in employees
                    if employee.role == role.strip().upper()
                ]

            return LeaveService._success(
                f"Found {len(employees)} employees",
                [
                    LeaveService._employee_to_dict(employee)
                    for employee in employees
                ]
            )

    # ========================================================
    # 3. SEARCH EMPLOYEES
    # ========================================================

    @staticmethod
    def search_employees(query: str):

        query = query.strip().lower()

        if not query:
            return LeaveService._error(
                "Search query cannot be empty"
            )

        with SessionLocal() as db:

            employees = EmployeeRepository.get_all(db)

            results = []

            for employee in employees:

                searchable_fields = [
                    employee.employee_id,
                    employee.name,
                    employee.email,
                    employee.department,
                    employee.designation
                ]

                if employee.is_active and any(
                    query in field.lower()
                    for field in searchable_fields
                ):
                    results.append(
                        LeaveService._employee_to_dict(
                            employee
                        )
                    )

            return LeaveService._success(
                f"Found {len(results)} matching employees",
                results
            )

    # ========================================================
    # 4. GET REPORTING MANAGER
    # ========================================================

    @staticmethod
    def get_reporting_manager(employee_id: str):

        try:
            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                manager = EmployeeRepository.get_manager(
                    db, employee.employee_id
                )

                if not manager:
                    return LeaveService._error(
                        "No reporting manager assigned"
                    )

                return LeaveService._success(
                    "Reporting manager retrieved",
                    LeaveService._employee_to_dict(manager)
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 5. GET MANAGER TEAM MEMBERS
    # ========================================================

    @staticmethod
    def get_team_members(manager_id: str):

        try:
            with SessionLocal() as db:

                manager = LeaveService._get_employee(
                    db, manager_id
                )

                if manager.role not in ["MANAGER", "ADMIN"]:
                    raise ValueError(
                        "Employee is not a manager or admin"
                    )

                members = EmployeeRepository.get_team_members(
                    db, manager.employee_id
                )

                return LeaveService._success(
                    f"Found {len(members)} team members",
                    [
                        LeaveService._employee_to_dict(member)
                        for member in members
                    ]
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 6. GET LEAVE TYPES
    # ========================================================

    @staticmethod
    def get_leave_types():

        with SessionLocal() as db:

            leave_types = LeaveTypeRepository.get_all(db)

            data = [
                {
                    "leave_code": leave_type.code,
                    "name": leave_type.name,
                    "annual_quota": leave_type.annual_quota,
                    "description": leave_type.description
                }
                for leave_type in leave_types
            ]

            return LeaveService._success(
                "Available leave types retrieved", data
            )

    # ========================================================
    # 7. CHECK LEAVE BALANCE
    # ========================================================

    @staticmethod
    def check_leave_balance(
        employee_id: str,
        leave_code: Optional[str] = None,
        year: Optional[int] = None
    ):

        try:
            year = LeaveService._validate_year(year)

            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                if leave_code:

                    leave_type = LeaveService._get_leave_type(
                        db, leave_code
                    )

                    balance = LeaveBalanceRepository.get_balance(
                        db,
                        employee.employee_id,
                        leave_type.leave_type_id,
                        year
                    )

                    if not balance:
                        raise ValueError(
                            f"No leave balance allocated for {year}"
                        )

                    balances = [balance]

                else:

                    balances = (
                        LeaveBalanceRepository.get_all_balances(
                            db, employee.employee_id, year
                        )
                    )

                if not balances:
                    raise ValueError(
                        f"No leave balances allocated for {year}"
                    )

                data = [
                    LeaveService._balance_to_dict(db, balance)
                    for balance in balances
                ]

                return LeaveService._success(
                    "Leave balance retrieved",
                    {
                        "employee_id": employee.employee_id,
                        "employee_name": employee.name,
                        "year": year,
                        "balances": data,
                        "total_allocated": sum(
                            item["allocated"] for item in data
                        ),
                        "total_carried_forward": sum(
                            item["carried_forward"] for item in data
                        ),
                        "total_used": sum(
                            item["used"] for item in data
                        ),
                        "total_pending": sum(
                            item["pending"] for item in data
                        ),
                        "total_available": sum(
                            item["available"] for item in data
                        )
                    }
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # DATE VALIDATION HELPER
    # ========================================================

    @staticmethod
    def _validate_dates(db, leave_type, dates):

        if not dates:
            raise ValueError(
                "At least one leave date is required"
            )

        parsed_dates = []

        for value in dates:

            try:
                parsed = date.fromisoformat(value)

                if parsed.isoformat() != value:
                    raise ValueError

                parsed_dates.append(parsed)

            except (ValueError, TypeError):
                raise ValueError(
                    f"Invalid date: {value}. "
                    "Use YYYY-MM-DD format"
                )

        if len(parsed_dates) != len(set(parsed_dates)):
            raise ValueError(
                "Duplicate leave dates are not allowed"
            )

        parsed_dates.sort()

        today = LeaveService._today()

        policy = LeavePolicyRepository.get_by_leave_type(
            db, leave_type.leave_type_id
        )

        if not policy:
            raise ValueError(
                "Leave policy is not configured"
            )

        for leave_date in parsed_dates:

            if leave_date < today:
                raise ValueError(
                    f"Past date not allowed: {leave_date}"
                )

            if leave_date.weekday() >= 5:
                raise ValueError(
                    f"Weekend not allowed: {leave_date}"
                )

            holiday = HolidayRepository.get_by_date(
                db, leave_date
            )

            if holiday and not holiday.is_optional:
                raise ValueError(
                    f"{leave_date} is a company holiday: "
                    f"{holiday.name}"
                )

            if leave_type.code == "FL":

                if not holiday or not holiday.is_optional:
                    raise ValueError(
                        f"{leave_date} is not an "
                        "eligible optional holiday"
                    )

            notice_days = (leave_date - today).days

            if notice_days < policy.min_notice_days:
                raise ValueError(
                    f"{leave_type.name} requires "
                    f"{policy.min_notice_days} days "
                    "advance notice"
                )

        # Validate consecutive calendar days
        longest_streak = 1
        current_streak = 1

        for index in range(1, len(parsed_dates)):

            difference = (
                parsed_dates[index]
                - parsed_dates[index - 1]
            ).days

            if difference == 1:
                current_streak += 1
            else:
                current_streak = 1

            longest_streak = max(
                longest_streak, current_streak
            )

        if (
            policy.max_consecutive_days is not None
            and longest_streak > policy.max_consecutive_days
        ):
            raise ValueError(
                f"{leave_type.name} allows a maximum of "
                f"{policy.max_consecutive_days} "
                "consecutive leave days"
            )

        return parsed_dates

    # ========================================================
    # 8. VALIDATE LEAVE DATES
    # ========================================================

    @staticmethod
    def validate_leave_dates(
        leave_code: str,
        dates: list[str]
    ):

        try:
            with SessionLocal() as db:

                leave_type = LeaveService._get_leave_type(
                    db, leave_code
                )

                validated_dates = LeaveService._validate_dates(
                    db, leave_type, dates
                )

                return LeaveService._success(
                    "All leave dates are valid",
                    {
                        "leave_code": leave_type.code,
                        "dates": [
                            item.isoformat()
                            for item in validated_dates
                        ],
                        "total_days": len(validated_dates)
                    }
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 9. APPLY FOR LEAVE
    # ========================================================

    @staticmethod
    def apply_for_leave(
        employee_id: str,
        leave_code: str,
        dates: list[str],
        reason: str
    ):

        try:

            if not reason.strip():
                raise ValueError("Leave reason is required")

            with SessionLocal.begin() as db:

                # Serialize leave operations per employee
                employee = LeaveService._get_employee(
                    db, employee_id, lock=True
                )

                leave_type = LeaveService._get_leave_type(
                    db, leave_code
                )

                validated_dates = LeaveService._validate_dates(
                    db, leave_type, dates
                )

                conflicts = (
                    LeaveRequestRepository.get_conflicting_dates(
                        db,
                        employee.employee_id,
                        validated_dates
                    )
                )

                if conflicts:
                    raise ValueError(
                        "Existing pending or approved leave "
                        "found for: "
                        + ", ".join(
                            item.isoformat()
                            for item in conflicts
                        )
                    )

                # Group dates by year
                year_counts = Counter(
                    item.year for item in validated_dates
                )

                for year, days in sorted(year_counts.items()):

                    balance = LeaveBalanceRepository.get_balance(
                        db,
                        employee.employee_id,
                        leave_type.leave_type_id,
                        year,
                        lock=True
                    )

                    if not balance:
                        raise ValueError(
                            f"No leave balance allocated for {year}"
                        )

                    pending = LeaveBalanceRepository.get_pending_days(
                        db,
                        employee.employee_id,
                        leave_type.leave_type_id,
                        year
                    )

                    available = (
                        balance.remaining_days - pending
                    )

                    if days > available:
                        raise ValueError(
                            f"Insufficient {leave_type.name} "
                            f"balance for {year}. "
                            f"Requested: {days}, "
                            f"Available: {available}"
                        )

                request = LeaveRequestRepository.create(
                    db,
                    employee.employee_id,
                    leave_type.leave_type_id,
                    validated_dates,
                    reason.strip()
                )

                data = LeaveService._request_to_dict(request)

                return LeaveService._success(
                    "Leave application submitted successfully. "
                    "Awaiting approval.",
                    data
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 10. APPROVE LEAVE
    # ========================================================

    @staticmethod
    def approve_leave(
        request_id: str,
        manager_id: str
    ):

        try:
            with SessionLocal.begin() as db:

                request = LeaveService._lock_request(
                    db, request_id
                )

                manager = LeaveService._validate_manager(
                    db, manager_id, request
                )

                if request.status != "PENDING":
                    raise ValueError(
                        f"Cannot approve a {request.status} request"
                    )

                if any(
                    item.leave_date < LeaveService._today()
                    for item in request.dates
                ):
                    raise ValueError(
                        "Cannot approve expired leave dates"
                    )

                year_counts = Counter(
                    item.leave_date.year
                    for item in request.dates
                )

                for year, days in sorted(year_counts.items()):

                    balance = LeaveBalanceRepository.get_balance(
                        db,
                        request.employee_id,
                        request.leave_type_id,
                        year,
                        lock=True
                    )

                    if not balance:
                        raise ValueError(
                            f"Leave balance missing for {year}"
                        )

                    LeaveBalanceRepository.deduct_leave(
                        db, balance, days
                    )

                request.status = "APPROVED"
                request.reviewed_by = manager.employee_id
                request.reviewed_on = datetime.now(timezone.utc)

                # Refresh reviewer relationship
                request.reviewer = manager

                LeaveRequestRepository.save(db, request)

                return LeaveService._success(
                    "Leave approved successfully",
                    LeaveService._request_to_dict(request)
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 11. REJECT LEAVE
    # ========================================================

    @staticmethod
    def reject_leave(
        request_id: str,
        manager_id: str,
        rejection_reason: str
    ):

        try:

            if not rejection_reason.strip():
                raise ValueError(
                    "Rejection reason is required"
                )

            with SessionLocal.begin() as db:

                request = LeaveService._lock_request(
                    db, request_id
                )

                manager = LeaveService._validate_manager(
                    db, manager_id, request
                )

                if request.status != "PENDING":
                    raise ValueError(
                        f"Cannot reject a {request.status} request"
                    )

                request.status = "REJECTED"
                request.reviewed_by = manager.employee_id
                request.reviewed_on = datetime.now(timezone.utc)
                request.rejection_reason = rejection_reason.strip()

                request.reviewer = manager

                LeaveRequestRepository.save(db, request)

                return LeaveService._success(
                    "Leave rejected successfully",
                    LeaveService._request_to_dict(request)
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 12. TRACK LEAVE REQUEST
    # ========================================================

    @staticmethod
    def track_leave_request(request_id: str):

        try:
            with SessionLocal() as db:

                request = LeaveService._get_request(
                    db, request_id
                )

                return LeaveService._success(
                    "Leave request retrieved",
                    LeaveService._request_to_dict(request)
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 13. CANCEL LEAVE
    # ========================================================

    @staticmethod
    def cancel_leave(
        request_id: str,
        employee_id: str,
        cancellation_reason: str = "Cancelled by employee"
    ):

        try:

            if not cancellation_reason.strip():
                raise ValueError(
                    "Cancellation reason cannot be empty"
                )

            with SessionLocal.begin() as db:

                request = LeaveService._lock_request(
                    db, request_id
                )

                if (
                    request.employee_id
                    != employee_id.strip().upper()
                ):
                    raise ValueError(
                        "You can only cancel your own leave request"
                    )

                if request.status not in [
                    "PENDING", "APPROVED"
                ]:
                    raise ValueError(
                        f"Cannot cancel a {request.status} request"
                    )

                if request.status == "APPROVED":

                    today = LeaveService._today()

                    if any(
                        item.leave_date <= today
                        for item in request.dates
                    ):
                        raise ValueError(
                            "Approved leave can only be cancelled "
                            "if all leave dates are in the future"
                        )

                    year_counts = Counter(
                        item.leave_date.year
                        for item in request.dates
                    )

                    for year, days in sorted(year_counts.items()):

                        balance = (
                            LeaveBalanceRepository.get_balance(
                                db,
                                request.employee_id,
                                request.leave_type_id,
                                year,
                                lock=True
                            )
                        )

                        if not balance:
                            raise ValueError(
                                f"Leave balance missing for {year}"
                            )

                        LeaveBalanceRepository.restore_leave(
                            db, balance, days
                        )

                request.status = "CANCELLED"
                request.cancelled_on = datetime.now(timezone.utc)
                request.cancellation_reason = (
                    cancellation_reason.strip()
                )

                LeaveRequestRepository.save(db, request)

                return LeaveService._success(
                    "Leave cancelled successfully",
                    LeaveService._request_to_dict(request)
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 14. GET APPROVED LEAVE HISTORY
    # ========================================================

    @staticmethod
    def get_leave_history(employee_id: str):

        return LeaveService.get_leave_requests(
            employee_id,
            status="APPROVED"
        )

    # ========================================================
    # 15. GET ALL LEAVE REQUESTS
    # ========================================================

    @staticmethod
    def get_leave_requests(
        employee_id: str,
        status: Optional[str] = None
    ):

        try:

            if status:

                status = status.strip().upper()

                if status not in [
                    "PENDING",
                    "APPROVED",
                    "REJECTED",
                    "CANCELLED"
                ]:
                    raise ValueError("Invalid leave status")

            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                requests = (
                    LeaveRequestRepository.get_employee_requests(
                        db,
                        employee.employee_id,
                        status
                    )
                )

                return LeaveService._success(
                    f"Found {len(requests)} leave requests",
                    [
                        LeaveService._request_to_dict(request)
                        for request in requests
                    ]
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 16. GET LEAVE SUMMARY
    # ========================================================

    @staticmethod
    def get_leave_summary(
        employee_id: str,
        year: Optional[int] = None
    ):

        try:

            year = LeaveService._validate_year(year)

            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                balances = (
                    LeaveBalanceRepository.get_all_balances(
                        db, employee.employee_id, year
                    )
                )

                balance_data = [
                    LeaveService._balance_to_dict(db, balance)
                    for balance in balances
                ]

                requests = (
                    LeaveRequestRepository.get_employee_requests(
                        db, employee.employee_id
                    )
                )

                status_counts = {
                    "PENDING": 0,
                    "APPROVED": 0,
                    "REJECTED": 0,
                    "CANCELLED": 0
                }

                day_counts = status_counts.copy()

                for request in requests:

                    days_in_year = sum(
                        1 for item in request.dates
                        if item.leave_date.year == year
                    )

                    if days_in_year:

                        status_counts[request.status] += 1
                        day_counts[request.status] += days_in_year

                data = {
                    "employee_id": employee.employee_id,
                    "employee_name": employee.name,
                    "year": year,
                    "leave_balances": balance_data,
                    "total_allocated": sum(
                        item["allocated"]
                        for item in balance_data
                    ),
                    "total_carried_forward": sum(
                        item["carried_forward"]
                        for item in balance_data
                    ),
                    "total_used": sum(
                        item["used"]
                        for item in balance_data
                    ),
                    "total_pending": sum(
                        item["pending"]
                        for item in balance_data
                    ),
                    "total_available": sum(
                        item["available"]
                        for item in balance_data
                    ),
                    "total_requests": sum(
                        status_counts.values()
                    ),
                    "request_statistics": status_counts,
                    "leave_day_statistics": day_counts
                }

                return LeaveService._success(
                    "Leave summary retrieved", data
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 17. GET MANAGER PENDING APPROVALS
    # ========================================================

    @staticmethod
    def get_pending_approvals(
        manager_id: str
    ) -> dict:

        try:

            with SessionLocal() as db:

                manager = LeaveService._get_employee(
                    db,
                    manager_id
                )

                if manager.role not in {
                    "MANAGER",
                    "ADMIN"
                }:
                    raise ValueError(
                        "Only managers and admins can view pending approvals"
                    )

                # Admin: retrieve all pending requests.
                # Manager: retrieve direct reports' requests.

                requests = LeaveRequestRepository.get_pending_requests(
                    db,
                    manager_id=(
                        None
                        if manager.role == "ADMIN"
                        else manager.employee_id
                    )
                )

                data = []

                for request in requests:

                    request_data = LeaveService._request_to_dict(
                        request
                    )

                    request_data["employee_name"] = (
                        request.employee.name
                    )

                    data.append(request_data)

                return LeaveService._success(
                    f"{len(data)} pending leave request(s) found",
                    data
                )

        except ValueError as error:

            return LeaveService._error(str(error))

    # ========================================================
    # 18. GET COMPANY HOLIDAYS
    # ========================================================

    @staticmethod
    def get_holidays(year: Optional[int] = None):

        try:

            year = LeaveService._validate_year(year)

            with SessionLocal() as db:

                holidays = HolidayRepository.get_holidays(
                    db, year, optional=False
                )

                data = [
                    {
                        "date": holiday.holiday_date.isoformat(),
                        "name": holiday.name,
                        "description": holiday.description,
                        "is_optional": holiday.is_optional
                    }
                    for holiday in holidays
                ]

                return LeaveService._success(
                    f"Found {len(data)} company holidays",
                    data
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 19. GET OPTIONAL HOLIDAYS
    # ========================================================

    @staticmethod
    def get_optional_holidays(
        year: Optional[int] = None
    ):

        try:

            year = LeaveService._validate_year(year)

            with SessionLocal() as db:

                holidays = HolidayRepository.get_holidays(
                    db, year, optional=True
                )

                data = [
                    {
                        "date": holiday.holiday_date.isoformat(),
                        "name": holiday.name,
                        "eligible_leave_type": "FL"
                    }
                    for holiday in holidays
                ]

                return LeaveService._success(
                    f"Found {len(data)} optional holidays",
                    data
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 20. GET LEAVE POLICY
    # ========================================================

    @staticmethod
    def get_leave_policy(
        leave_code: Optional[str] = None
    ):

        try:
            with SessionLocal() as db:

                if leave_code:

                    leave_type = LeaveService._get_leave_type(
                        db, leave_code
                    )

                    policy = LeavePolicyRepository.get_by_leave_type(
                        db, leave_type.leave_type_id
                    )

                    if not policy:
                        raise ValueError(
                            "Leave policy not found"
                        )

                    policies = [policy]

                else:

                    policies = LeavePolicyRepository.get_all(db)

                return LeaveService._success(
                    "Leave policies retrieved",
                    [
                        LeaveService._policy_to_dict(policy)
                        for policy in policies
                    ]
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))

    # ========================================================
    # 21. GREET EMPLOYEE
    # ========================================================

    @staticmethod
    def greet_employee(employee_id: str):

        try:
            with SessionLocal() as db:

                employee = LeaveService._get_employee(
                    db, employee_id
                )

                current_time = datetime.now(
                    ZoneInfo("Asia/Kolkata")
                )

                hour = current_time.hour

                if hour < 12:
                    greeting = "Good morning"
                elif hour < 17:
                    greeting = "Good afternoon"
                else:
                    greeting = "Good evening"

                return LeaveService._success(
                    f"{greeting}, {employee.name}! "
                    "Welcome to the Employee Leave Management "
                    "System. How can I assist you today?",
                    {
                        "employee_id": employee.employee_id,
                        "name": employee.name,
                        "department": employee.department,
                        "designation": employee.designation
                    }
                )

        except ValueError as exc:
            return LeaveService._error(str(exc))
