
from faker import Faker
from datetime import date

from sqlalchemy import select

from src.database import SessionLocal
from src.models import (
    Employee,
    LeaveType,
    LeaveBalance,
    LeavePolicy,
    Holiday
)


# ============================================================
# 1. SEED EMPLOYEES
# ============================================================

def seed_employees(db):

    fake = Faker("en_IN")
    fake.seed_instance(42)

    # Existing employees and managers
    employees = [
        {
            "employee_id": "EMP004",
            "name": "Priya Sharma",
            "email": "priya@company.com",
            "department": "Engineering",
            "designation": "Engineering Manager",
            "role": "MANAGER",
            "manager_id": None
        },
        {
            "employee_id": "EMP005",
            "name": "Neha Verma",
            "email": "neha@company.com",
            "department": "Human Resources",
            "designation": "HR Manager",
            "role": "ADMIN",
            "manager_id": None
        },
        {
            "employee_id": "EMP001",
            "name": "Yuvraj",
            "email": "yuvraj@company.com",
            "department": "Engineering",
            "designation": "Generative AI Engineer",
            "role": "EMPLOYEE",
            "manager_id": "EMP004"
        },
        {
            "employee_id": "EMP002",
            "name": "Rahul",
            "email": "rahul@company.com",
            "department": "Engineering",
            "designation": "Software Engineer",
            "role": "EMPLOYEE",
            "manager_id": "EMP004"
        },
        {
            "employee_id": "EMP003",
            "name": "Amit",
            "email": "amit@company.com",
            "department": "Human Resources",
            "designation": "HR Executive",
            "role": "EMPLOYEE",
            "manager_id": "EMP005"
        }
    ]

    # Department configuration
    departments = [
        {
            "department": "Engineering",
            "manager_designation": "Engineering Manager",
            "employee_count": 13,
            "designations": [
                "Generative AI Engineer",
                "Software Engineer",
                "Machine Learning Engineer",
                "Data Engineer",
                "DevOps Engineer",
                "QA Engineer",
                "Backend Developer"
            ]
        },
        {
            "department": "Human Resources",
            "manager_designation": "HR Manager",
            "employee_count": 4,
            "designations": [
                "HR Executive",
                "Talent Acquisition Specialist",
                "HR Business Partner"
            ]
        },
        {
            "department": "Finance",
            "manager_designation": "Finance Manager",
            "employee_count": 5,
            "designations": [
                "Financial Analyst",
                "Accountant",
                "Finance Executive"
            ]
        },
        {
            "department": "Operations",
            "manager_designation": "Operations Manager",
            "employee_count": 7,
            "designations": [
                "Operations Executive",
                "Business Analyst",
                "Process Analyst"
            ]
        },
        {
            "department": "Sales",
            "manager_designation": "Sales Manager",
            "employee_count": 5,
            "designations": [
                "Sales Executive",
                "Business Development Executive",
                "Account Executive"
            ]
        },
        {
            "department": "Marketing",
            "manager_designation": "Marketing Manager",
            "employee_count": 5,
            "designations": [
                "Marketing Executive",
                "Digital Marketing Specialist",
                "Content Strategist"
            ]
        }
    ]

    next_employee_id = 6

    # Generate department managers and employees
    for department_data in departments:

        department = department_data["department"]

        # Generate manager
        manager_id = f"EMP{next_employee_id:03d}"

        employees.append({
            "employee_id": manager_id,
            "name": fake.name(),
            "email": f"{manager_id.lower()}@company.com",
            "department": department,
            "designation": department_data[
                "manager_designation"
            ],
            "role": "MANAGER",
            "manager_id": None
        })

        next_employee_id += 1

        # Generate employees reporting to the manager
        for _ in range(department_data["employee_count"]):

            employee_id = f"EMP{next_employee_id:03d}"

            employees.append({
                "employee_id": employee_id,
                "name": fake.name(),
                "email": f"{employee_id.lower()}@company.com",
                "department": department,
                "designation": fake.random_element(
                    elements=department_data["designations"]
                ),
                "role": "EMPLOYEE",
                "manager_id": manager_id
            })

            next_employee_id += 1

    # Validate generated dataset size
    if len(employees) != 50:
        raise ValueError(
            f"Expected 50 employees, generated {len(employees)}"
        )

    # Insert only employees that do not already exist
    inserted_count = 0
    skipped_count = 0

    for employee_data in employees:

        existing = db.get(
            Employee,
            employee_data["employee_id"]
        )

        if existing:
            skipped_count += 1
            continue

        db.add(Employee(**employee_data))
        db.flush()

        inserted_count += 1

    print("Employees seeded successfully")
    print(f"New employees inserted: {inserted_count}")
    print(f"Existing employees skipped: {skipped_count}")
    print(f"Total configured employees: {len(employees)}")


# ============================================================
# 2. SEED LEAVE TYPES
# ============================================================

def seed_leave_types(db):

    leave_types = [
        {
            "name": "Casual Leave",
            "code": "CL",
            "annual_quota": 8,
            "description": "Personal and casual requirements"
        },
        {
            "name": "Sick Leave",
            "code": "SL",
            "annual_quota": 8,
            "description": "Medical and health-related leave"
        },
        {
            "name": "Flexi Leave",
            "code": "FL",
            "annual_quota": 4,
            "description": "Optional company holidays"
        },
        {
            "name": "Earned Leave",
            "code": "EL",
            "annual_quota": 12,
            "description": "Planned vacations and extended leave"
        }
    ]

    for leave_data in leave_types:

        existing = db.scalar(
            select(LeaveType).where(
                LeaveType.code == leave_data["code"]
            )
        )

        if not existing:
            db.add(LeaveType(**leave_data))

    db.flush()

    print("Leave types seeded successfully")


# ============================================================
# 3. SEED EMPLOYEE LEAVE BALANCES
# ============================================================

def seed_leave_balances(db):

    employees = db.scalars(
        select(Employee)
    ).all()

    leave_types = db.scalars(
        select(LeaveType)
    ).all()

    current_year = date.today().year

    years = [current_year, current_year + 1]

    for employee in employees:

        for leave_type in leave_types:

            for year in years:

                existing = db.scalar(
                    select(LeaveBalance).where(
                        LeaveBalance.employee_id
                        == employee.employee_id,

                        LeaveBalance.leave_type_id
                        == leave_type.leave_type_id,

                        LeaveBalance.year == year
                    )
                )

                if not existing:

                    balance = LeaveBalance(
                        employee_id=employee.employee_id,
                        leave_type_id=leave_type.leave_type_id,
                        year=year,
                        total_days=leave_type.annual_quota,
                        used_days=0,
                        carried_forward_days=0
                    )

                    db.add(balance)

    db.flush()

    print("Leave balances seeded successfully")


# ============================================================
# 4. SEED LEAVE POLICIES
# ============================================================

def seed_leave_policies(db):

    policies = {
        "CL": {
            "policy_details": (
                "Casual leave is available for personal "
                "requirements with one day advance notice."
            ),
            "min_notice_days": 1,
            "max_consecutive_days": 3,
            "requires_approval": True,
            "carry_forward_allowed": False,
            "max_carry_forward_days": 0
        },
        "SL": {
            "policy_details": (
                "Sick leave is available for medical "
                "requirements without advance notice."
            ),
            "min_notice_days": 0,
            "max_consecutive_days": None,
            "requires_approval": True,
            "carry_forward_allowed": False,
            "max_carry_forward_days": 0
        },
        "FL": {
            "policy_details": (
                "Flexi leave can be applied for designated "
                "optional company holidays."
            ),
            "min_notice_days": 1,
            "max_consecutive_days": 1,
            "requires_approval": True,
            "carry_forward_allowed": False,
            "max_carry_forward_days": 0
        },
        "EL": {
            "policy_details": (
                "Earned leave is available for planned "
                "vacations with seven days advance notice."
            ),
            "min_notice_days": 7,
            "max_consecutive_days": 15,
            "requires_approval": True,
            "carry_forward_allowed": True,
            "max_carry_forward_days": 10
        }
    }

    for code, policy_data in policies.items():

        leave_type = db.scalar(
            select(LeaveType).where(
                LeaveType.code == code
            )
        )

        existing = db.scalar(
            select(LeavePolicy).where(
                LeavePolicy.leave_type_id
                == leave_type.leave_type_id
            )
        )

        if not existing:

            db.add(
                LeavePolicy(
                    leave_type_id=leave_type.leave_type_id,
                    **policy_data
                )
            )

    db.flush()

    print("Leave policies seeded successfully")


# ============================================================
# 5. SEED HOLIDAYS
# ============================================================

def seed_holidays(db):

    holidays = [
        {
            "holiday_date": date(2026, 12, 25),
            "name": "Christmas",
            "is_optional": False
        },
        {
            "holiday_date": date(2027, 1, 1),
            "name": "New Year",
            "is_optional": False
        },
        {
            "holiday_date": date(2027, 1, 14),
            "name": "Makar Sankranti",
            "is_optional": True
        },
        {
            "holiday_date": date(2027, 1, 26),
            "name": "Republic Day",
            "is_optional": False
        },
        {
            "holiday_date": date(2027, 10, 2),
            "name": "Gandhi Jayanti",
            "is_optional": False
        },
        {
            "holiday_date": date(2027, 12, 24),
            "name": "Christmas Eve",
            "is_optional": True
        }
    ]

    for holiday_data in holidays:

        existing = db.get(
            Holiday,
            holiday_data["holiday_date"]
        )

        if not existing:
            db.add(Holiday(**holiday_data))

    db.flush()

    print("Holidays seeded successfully")


# ============================================================
# 6. MAIN SEED FUNCTION
# ============================================================

def seed_database():

    with SessionLocal() as db:

        try:

            seed_employees(db)
            seed_leave_types(db)
            seed_leave_balances(db)
            seed_leave_policies(db)
            seed_holidays(db)

            db.commit()

            print("-" * 50)
            print("Database seeded successfully!")
            print("-" * 50)

        except Exception:

            db.rollback()

            print("Database seeding failed.")

            raise


if __name__ == "__main__":
    seed_database()
