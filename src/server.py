
import json

from typing import Optional

from mcp.server.fastmcp import FastMCP

from src.services import LeaveService
from src.secure_executor import SecureToolExecutor


mcp = FastMCP("Employee Leave Management System")


# ============================================================
# 1. EMPLOYEE DETAILS
# ============================================================

@mcp.tool()
def get_employee_details(employee_id: str) -> dict:
    """Get employee information using an employee ID."""

    return SecureToolExecutor.execute(
        tool_name="get_employee_details",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.get_employee_details(employee_id)
        )
    )


# ============================================================
# 2. GET ALL EMPLOYEES
# ============================================================

@mcp.tool()
def get_all_employees(
    department: Optional[str] = None,
    role: Optional[str] = None
) -> dict:
    """
    Retrieve employees with optional department and role filters.
    Managers can view direct reports.
    Admins can view all active employees.
    """

    return SecureToolExecutor.execute(
        tool_name="get_all_employees",
        operation=lambda user: (
            LeaveService.get_all_employees(
                department=department,
                role=role
            )
        )
    )


# ============================================================
# 3. SEARCH EMPLOYEES
# ============================================================

@mcp.tool()
def search_employees(query: str) -> dict:
    """
    Search accessible employees by ID, name, email,
    department or designation.
    """

    return SecureToolExecutor.execute(
        tool_name="search_employees",
        operation=lambda user: (
            LeaveService.search_employees(query)
        )
    )


# ============================================================
# 4. REPORTING MANAGER
# ============================================================

@mcp.tool()
def get_reporting_manager(employee_id: str) -> dict:
    """Retrieve the reporting manager of an accessible employee."""

    return SecureToolExecutor.execute(
        tool_name="get_reporting_manager",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.get_reporting_manager(employee_id)
        )
    )


# ============================================================
# 5. TEAM MEMBERS
# ============================================================

@mcp.tool()
def get_team_members(manager_id: str) -> dict:
    """Retrieve direct reports of an authorized manager."""

    return SecureToolExecutor.execute(
        tool_name="get_team_members",
        manager_id=manager_id,
        operation=lambda user: (
            LeaveService.get_team_members(manager_id)
        )
    )


# ============================================================
# 6. LEAVE TYPES
# ============================================================

@mcp.tool()
def get_leave_types() -> dict:
    """
    Retrieve available leave types:
    CL - Casual Leave
    SL - Sick Leave
    FL - Flexi Leave
    EL - Earned Leave
    """

    return SecureToolExecutor.execute(
        tool_name="get_leave_types",
        operation=lambda user: (
            LeaveService.get_leave_types()
        )
    )


# ============================================================
# 7. CHECK LEAVE BALANCE
# ============================================================

@mcp.tool()
def check_leave_balance(
    employee_id: str,
    leave_code: Optional[str] = None,
    year: Optional[int] = None
) -> dict:
    """
    Check allocated, used, pending and available leave balance.
    Optionally filter by leave type and year.
    """

    return SecureToolExecutor.execute(
        tool_name="check_leave_balance",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.check_leave_balance(
                employee_id=employee_id,
                leave_code=leave_code,
                year=year
            )
        )
    )


# ============================================================
# 8. VALIDATE LEAVE DATES
# ============================================================

@mcp.tool()
def validate_leave_dates(
    leave_code: str,
    dates: list[str]
) -> dict:
    """
    Validate leave dates against weekends, holidays,
    notice periods and leave policies.

    Dates must use YYYY-MM-DD format.
    """

    return SecureToolExecutor.execute(
        tool_name="validate_leave_dates",
        operation=lambda user: (
            LeaveService.validate_leave_dates(
                leave_code=leave_code,
                dates=dates
            )
        )
    )


# ============================================================
# 9. APPLY FOR LEAVE
# ============================================================

@mcp.tool()
def apply_for_leave(
    employee_id: str,
    leave_code: str,
    dates: list[str],
    reason: str
) -> dict:
    """
    Apply for leave for the authenticated employee only.

    Dates must use YYYY-MM-DD format.
    Confirm the leave details with the user before applying.
    """

    return SecureToolExecutor.execute(
        tool_name="apply_for_leave",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.apply_for_leave(
                employee_id=user.employee_id,
                leave_code=leave_code,
                dates=dates,
                reason=reason
            )
        )
    )


# ============================================================
# 10. APPROVE LEAVE
# ============================================================

@mcp.tool()
def approve_leave(
    request_id: str,
    manager_id: str
) -> dict:
    """
    Approve a pending leave request.

    Managers can approve direct reports' requests.
    Admins can approve requests across the company.
    Self-approval is prohibited.

    Obtain user confirmation before approval.
    """

    return SecureToolExecutor.execute(
        tool_name="approve_leave",
        manager_id=manager_id,
        request_id=request_id,
        operation=lambda user: (
            LeaveService.approve_leave(
                request_id=request_id,
                manager_id=user.employee_id
            )
        )
    )


# ============================================================
# 11. REJECT LEAVE
# ============================================================

@mcp.tool()
def reject_leave(
    request_id: str,
    manager_id: str,
    rejection_reason: str
) -> dict:
    """
    Reject a pending leave request with a reason.

    Only authorized managers and admins can reject requests.
    Obtain user confirmation before rejection.
    """

    return SecureToolExecutor.execute(
        tool_name="reject_leave",
        manager_id=manager_id,
        request_id=request_id,
        operation=lambda user: (
            LeaveService.reject_leave(
                request_id=request_id,
                manager_id=user.employee_id,
                rejection_reason=rejection_reason
            )
        )
    )


# ============================================================
# 12. TRACK LEAVE REQUEST
# ============================================================

@mcp.tool()
def track_leave_request(request_id: str) -> dict:
    """Track an authorized leave request using its request ID."""

    return SecureToolExecutor.execute(
        tool_name="track_leave_request",
        request_id=request_id,
        operation=lambda user: (
            LeaveService.track_leave_request(request_id)
        )
    )


# ============================================================
# 13. CANCEL LEAVE
# ============================================================

@mcp.tool()
def cancel_leave(
    request_id: str,
    employee_id: str,
    cancellation_reason: str = "Cancelled by employee"
) -> dict:
    """
    Cancel an owned pending or approved future leave request.
    Approved leave cancellation restores the applicable balance.

    Obtain user confirmation before cancellation.
    """

    return SecureToolExecutor.execute(
        tool_name="cancel_leave",
        employee_id=employee_id,
        request_id=request_id,
        operation=lambda user: (
            LeaveService.cancel_leave(
                request_id=request_id,
                employee_id=user.employee_id,
                cancellation_reason=cancellation_reason
            )
        )
    )


# ============================================================
# 14. LEAVE HISTORY
# ============================================================

@mcp.tool()
def get_leave_history(employee_id: str) -> dict:
    """Retrieve approved leave history for an accessible employee."""

    return SecureToolExecutor.execute(
        tool_name="get_leave_history",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.get_leave_history(employee_id)
        )
    )


# ============================================================
# 15. GET LEAVE REQUESTS
# ============================================================

@mcp.tool()
def get_leave_requests(
    employee_id: str,
    status: Optional[str] = None
) -> dict:
    """
    Retrieve employee leave requests.

    Optional status:
    PENDING, APPROVED, REJECTED or CANCELLED.
    """

    return SecureToolExecutor.execute(
        tool_name="get_leave_requests",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.get_leave_requests(
                employee_id=employee_id,
                status=status
            )
        )
    )


# ============================================================
# 16. LEAVE SUMMARY
# ============================================================

@mcp.tool()
def get_leave_summary(
    employee_id: str,
    year: Optional[int] = None
) -> dict:
    """
    Retrieve leave statistics, balances and request counts
    for an accessible employee and selected year.
    """

    return SecureToolExecutor.execute(
        tool_name="get_leave_summary",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.get_leave_summary(
                employee_id=employee_id,
                year=year
            )
        )
    )


# ============================================================
# 17. PENDING APPROVALS
# ============================================================

@mcp.tool()
def get_pending_approvals(
    manager_id: str
) -> dict:
    """
    Retrieve pending leave approvals for the authenticated actor.

    Managers receive their direct reports' requests.
    Admins receive company-wide pending requests.

    Supply the authenticated manager or admin employee ID.
    """

    def operation(user):

        # Enforce actor identity for pending approval scope.
        if manager_id.strip().upper() != user.employee_id:
            return {
                "success": False,
                "message": "Access denied. Use your own employee ID."
            }

        return LeaveService.get_pending_approvals(
            manager_id=user.employee_id
        )

    return SecureToolExecutor.execute(
        tool_name="get_pending_approvals",
        manager_id=manager_id,
        operation=operation
    )


# ============================================================
# 18. COMPANY HOLIDAYS
# ============================================================

@mcp.tool()
def get_holidays(
    year: Optional[int] = None
) -> dict:
    """Retrieve mandatory company holidays for a selected year."""

    return SecureToolExecutor.execute(
        tool_name="get_holidays",
        operation=lambda user: (
            LeaveService.get_holidays(year=year)
        )
    )


# ============================================================
# 19. OPTIONAL HOLIDAYS
# ============================================================

@mcp.tool()
def get_optional_holidays(
    year: Optional[int] = None
) -> dict:
    """Retrieve optional holidays eligible for Flexi Leave."""

    return SecureToolExecutor.execute(
        tool_name="get_optional_holidays",
        operation=lambda user: (
            LeaveService.get_optional_holidays(year=year)
        )
    )


# ============================================================
# 20. LEAVE POLICY
# ============================================================

@mcp.tool()
def get_leave_policy(
    leave_code: Optional[str] = None
) -> dict:
    """
    Retrieve company leave policies, annual quotas,
    notice periods and carry-forward rules.
    """

    return SecureToolExecutor.execute(
        tool_name="get_leave_policy",
        operation=lambda user: (
            LeaveService.get_leave_policy(
                leave_code=leave_code
            )
        )
    )


# ============================================================
# 21. GREET EMPLOYEE
# ============================================================

@mcp.tool()
def greet_employee(employee_id: str) -> dict:
    """Generate a personalized greeting for an accessible employee."""

    return SecureToolExecutor.execute(
        tool_name="greet_employee",
        employee_id=employee_id,
        operation=lambda user: (
            LeaveService.greet_employee(employee_id)
        )
    )


# ============================================================
# MCP RESOURCES
# ============================================================

@mcp.resource("leave-policy://company")
def company_leave_policy() -> str:
    """Authenticated access to company leave policies."""

    result = get_leave_policy()

    return json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    )


@mcp.resource("leave-types://company")
def company_leave_types() -> str:
    """Authenticated access to available leave types."""

    result = get_leave_types()

    return json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    )


@mcp.resource("holidays://company/{year}")
def company_holidays(year: str) -> str:
    """Authenticated access to company holidays."""

    try:
        selected_year = int(year)

    except ValueError:

        return json.dumps({
            "success": False,
            "message": "Invalid year"
        })

    result = get_holidays(year=selected_year)

    return json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    )


# ============================================================
# MCP PROMPT 1: EMPLOYEE LEAVE REPORT
# ============================================================

@mcp.prompt()
def employee_leave_report(
    employee_id: str,
    year: int
) -> str:

    return f"""
Generate an employee leave report.

Employee ID: {employee_id}
Year: {year}

Use the following MCP tools:

1. get_employee_details
2. check_leave_balance
3. get_leave_summary
4. get_leave_requests

Include:

- Employee information
- Leave allocation
- Used leave
- Pending leave
- Available leave
- Request statistics
- Leave history for the selected year

Respect authentication and authorization restrictions.
Stop if the required data is denied.
Do not fabricate information.
"""


# ============================================================
# MCP PROMPT 2: LEAVE APPLICATION ASSISTANT
# ============================================================

@mcp.prompt()
def leave_application_assistant(
    employee_id: str,
    leave_code: str,
    dates: str,
    reason: str
) -> str:

    return f"""
Assist the authenticated employee with a leave application.

Employee ID: {employee_id}
Leave type: {leave_code}
Requested dates: {dates}
Reason: {reason}

Workflow:

1. Retrieve employee details.
2. Retrieve the applicable leave policy.
3. Validate the requested dates.
4. Check available leave balance for every applicable year.
5. Summarize the proposed application.
6. Ask the user for explicit confirmation.
7. Only after confirmation, call apply_for_leave.
8. Display the request ID and application status.

Respect all authentication and authorization restrictions.
Do not impersonate another employee.
Do not bypass failed validation or insufficient balance.
"""


# ============================================================
# MCP PROMPT 3: MANAGER APPROVAL DASHBOARD
# ============================================================

@mcp.prompt()
def manager_approval_dashboard(
    manager_id: str
) -> str:

    return f"""
Generate a leave approval dashboard.

Manager or Admin ID: {manager_id}

Use:

1. get_employee_details
2. get_team_members
3. get_pending_approvals
4. check_leave_balance, when authorized

Display:

- Pending request count
- Employee name
- Request ID
- Leave type
- Requested dates
- Number of leave days
- Application reason
- Current status

Do not automatically approve or reject requests.
Obtain explicit user confirmation before any modification.
Respect the authenticated user's access scope.
"""


# ============================================================
# MCP PROMPT 4: LEAVE PLANNING ASSISTANT
# ============================================================

@mcp.prompt()
def leave_planning_assistant(
    employee_id: str,
    year: int
) -> str:

    return f"""
Help an employee plan leave for the selected year.

Employee ID: {employee_id}
Year: {year}

Use:

1. get_employee_details
2. check_leave_balance
3. get_leave_policy
4. get_holidays
5. get_optional_holidays
6. get_leave_requests
7. validate_leave_dates

Suggest suitable leave dates based on:

- Available leave balance
- Weekends
- Mandatory holidays
- Optional holidays
- Existing leave requests
- Notice periods
- Leave policy restrictions

Do not apply for leave automatically.
Respect authentication and authorization restrictions.
Clearly distinguish suggestions from approved leave.
"""


# ============================================================
# MCP PROMPT 5: DEPARTMENT LEAVE ANALYSIS
# ============================================================

@mcp.prompt()
def department_leave_analysis(
    department: str,
    year: int
) -> str:

    return f"""
Generate leave analysis for the accessible employees
in the requested department.

Department: {department}
Year: {year}

Use:

1. get_all_employees with the department filter
2. get_leave_summary for each accessible employee
3. get_leave_requests for date-level analysis

Analyze:

- Accessible employee count
- Total allocated leave
- Total used leave
- Total pending leave
- Total available leave
- Leave utilization percentage
- Overlapping approved leave dates
- Potential staffing concerns

Clearly state the scope of the analysis.
Managers may receive only their direct reports' data.
Do not present partial results as company-wide statistics.
Do not fabricate missing information.
Do not bypass authorization restrictions.
"""


# ============================================================
# START MCP SERVER
# ============================================================

if __name__ == "__main__":
    mcp.run(transport="stdio")
