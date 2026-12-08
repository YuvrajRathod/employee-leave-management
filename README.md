# Employee Leave Management System — MCP Server

A secure, database-driven Employee Leave Management System built using the Model Context Protocol (MCP), Python, PostgreSQL and SQLAlchemy.

The system enables AI assistants such as Claude to interact with enterprise leave management functionality through natural language using MCP tools, resources and reusable prompts.

It supports employee management, leave applications, balance tracking, approval workflows, JWT authentication, role-based access control, session management and security audit logging.

## 1. Project Objectives

- Build an enterprise-oriented MCP server.
- Enable natural language interaction with business operations.
- Integrate MCP tools with a persistent PostgreSQL database.
- Implement secure authentication and authorization.
- Support employee, manager and administrator workflows.
- Maintain a modular and scalable backend architecture.
- Prevent unauthorized access and employee identity spoofing.

## 2. Key Features

| Feature | Description |
|---|---|
| Employee Management | Retrieve, search and filter employee information |
| Leave Balance | Track allocated, used, pending and available leaves |
| Leave Application | Apply for multiple leave dates |
| Date Validation | Validate weekends, holidays and leave policies |
| Leave Approval | Managers and administrators approve requests |
| Leave Rejection | Reject requests with a reason |
| Request Tracking | Track requests using unique request IDs |
| Leave Cancellation | Cancel pending or eligible approved leave |
| Leave History | Retrieve approved leave history |
| Leave Summary | Generate comprehensive leave statistics |
| Leave Policies | Retrieve organization-specific leave rules |
| Holiday Management | View mandatory and optional holidays |
| Authentication | JWT-based access and refresh tokens |
| Authorization | Role-based and ownership-based access control |
| Password Security | Argon2id password hashing |
| Session Management | Automatic token refresh and session revocation |
| Account Protection | Temporary account locking after failed login attempts |
| Audit Logging | Record authentication and authorization events |
| Concurrency Control | Database locking to prevent conflicting operations |

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Backend programming language |
| MCP SDK / FastMCP | MCP server implementation |
| PostgreSQL | Persistent relational database |
| SQLAlchemy | Object-relational mapping |
| Psycopg 3 | PostgreSQL database driver |
| PyJWT | JWT token generation and validation |
| Argon2id / pwdlib | Secure password hashing |
| Faker | Synthetic employee data generation |
| python-dotenv | Environment variable management |
| uv | Python dependency and environment management |
| Claude Desktop | AI assistant and MCP client |
| MCP Inspector | MCP protocol testing |

## 4. System Architecture

```text
+-------------------------------------+
|               User                  |
|       Natural Language Query        |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|       Claude / MCP Inspector        |
|              MCP Client             |
+------------------+------------------+
                   |
             MCP Protocol
             STDIO Transport
                   |
                   v
+-------------------------------------+
|          FastMCP Server             |
|    Tools | Resources | Prompts      |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|        Secure Tool Executor         |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|       Authentication Layer          |
|   JWT | Sessions | Token Refresh    |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|        Authorization Layer          |
|    RBAC | Ownership | Audit Logs    |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|           Service Layer             |
|   Business Logic | Validation       |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|          Repository Layer           |
|    Database Queries | Transactions  |
+------------------+------------------+
                   |
                   v
+-------------------------------------+
|       SQLAlchemy + PostgreSQL       |
+-------------------------------------+
```

The application follows a layered architecture that separates MCP communication, authentication, authorization, business logic and database operations.

## 5. Project Structure

```text
my-first-mcp-server/
|
|-- src/
|   |-- my_first_mcp_server/
|   |   |-- __init__.py
|   |
|   |-- server.py
|   |-- database.py
|   |-- models.py
|   |-- repository.py
|   |-- services.py
|   |-- seed_data.py
|   |
|   |-- security.py
|   |-- auth_repository.py
|   |-- auth_service.py
|   |-- authorization.py
|   |-- authorization_audit.py
|   |-- session_manager.py
|   |-- secure_executor.py
|   |-- auth_cli.py
|
|-- .env.example
|-- .gitignore
|-- .python-version
|-- pyproject.toml
|-- uv.lock
|-- README.md
```

### Module Responsibilities

| File | Responsibility |
|---|---|
| server.py | MCP tools, resources and prompts |
| database.py | Database connection and session configuration |
| models.py | SQLAlchemy database models |
| repository.py | Leave management database operations |
| services.py | Business logic and leave validation |
| seed_data.py | Populate initial demonstration data |
| security.py | Password hashing and JWT utilities |
| auth_repository.py | Authentication database operations |
| auth_service.py | Login, logout and token lifecycle |
| authorization.py | Role and ownership-based permissions |
| authorization_audit.py | Authentication and authorization audit events |
| session_manager.py | Local session storage and automatic refresh |
| secure_executor.py | Secure execution of MCP tools |
| auth_cli.py | Command-line authentication interface |

## 6. MCP Tools

The server exposes 21 MCP tools.

### Employee Management

| Tool | Description |
|---|---|
| get_employee_details | Retrieve employee information |
| get_all_employees | Retrieve accessible employee records |
| search_employees | Search employees |
| get_reporting_manager | Retrieve reporting manager details |
| get_team_members | Retrieve direct team members |
| greet_employee | Generate a personalized greeting |

### Leave Management

| Tool | Description |
|---|---|
| get_leave_types | Retrieve available leave categories |
| check_leave_balance | Retrieve leave balance |
| validate_leave_dates | Validate requested leave dates |
| apply_for_leave | Submit a leave request |
| approve_leave | Approve a pending request |
| reject_leave | Reject a pending request |
| track_leave_request | Track a request using its ID |
| cancel_leave | Cancel an eligible request |
| get_leave_history | Retrieve approved leave history |
| get_leave_requests | Retrieve requests by status |
| get_leave_summary | Generate leave statistics |
| get_pending_approvals | Retrieve pending approval requests |

### Company Information

| Tool | Description |
|---|---|
| get_holidays | Retrieve mandatory holidays |
| get_optional_holidays | Retrieve optional holidays |
| get_leave_policy | Retrieve leave policies |

## 7. MCP Resources

Resources provide company information to MCP clients.

The server provides:

- Company leave policies
- Available leave types
- Year-based company holiday information through a resource template

Access to company resources requires an authenticated session.

## 8. MCP Prompts

The server provides five reusable prompt templates.

| Prompt | Purpose |
|---|---|
| employee_leave_report | Generate an employee leave report |
| leave_application_assistant | Assist with leave applications |
| manager_approval_dashboard | Generate a manager approval dashboard |
| leave_planning_assistant | Assist employees with leave planning |
| department_leave_analysis | Analyze accessible department leave information |

These prompts guide AI assistants in selecting appropriate tools and performing multi-step workflows.

## 9. Database Design

The application uses ten PostgreSQL tables.

| Table | Purpose |
|---|---|
| employees | Employee profiles and reporting hierarchy |
| leave_types | Available leave categories |
| leave_balances | Annual employee leave balances |
| leave_requests | Leave requests and review information |
| leave_request_dates | Individual requested dates |
| holidays | Mandatory and optional holidays |
| leave_policies | Leave-specific business rules |
| user_credentials | Password hashes and account status |
| auth_sessions | Authentication sessions and refresh token hashes |
| audit_logs | Authentication and authorization events |

### Database Relationships

```text
Employee
   |
   |-- Leave Balances
   |
   |-- Leave Requests
   |       |
   |       +-- Leave Request Dates
   |
   +-- User Credential
           |
           |-- Authentication Sessions
           |
           +-- Audit Logs

Leave Type
   |
   |-- Leave Balances
   |-- Leave Requests
   +-- Leave Policy

Holiday
   +-- Independent holiday calendar
```

The database uses foreign keys, unique constraints, check constraints and transactional operations to maintain data integrity.

## 10. Leave Types and Policies

The demonstration system supports four leave categories.

| Leave Type | Code | Annual Quota |
|---|---|---:|
| Casual Leave | CL | 8 |
| Sick Leave | SL | 8 |
| Flexi Leave | FL | 4 |
| Earned Leave | EL | 12 |
| **Total** | | **32** |

### Leave Rules

| Rule | CL | SL | FL | EL |
|---|---:|---:|---:|---:|
| Minimum notice (days) | 1 | 0 | 1 | 7 |
| Maximum consecutive days per request | 3 | No configured limit | 1 | 15 |
| Approval required | Yes | Yes | Yes | Yes |
| Carry-forward policy | No | No | No | Yes |

Flexi Leave is restricted to eligible optional holidays.

Earned Leave has a configured maximum carry-forward allowance of 10 days. Automatic annual carry-forward processing is planned for a future release.

These policies are demonstration business rules and can be customized.

## 11. Role-Based Access Control

The system supports three roles.

| Permission | Employee | Manager | Admin |
|---|---|---|---|
| View own profile | Yes | Yes | Yes |
| View other employees | No | Direct reports | All |
| View employee leave balances | Own | Own and team | All |
| Apply for leave | Own | Own | Own |
| Approve leave | No | Direct reports | All except self |
| Reject leave | No | Direct reports | All except self |
| Cancel leave | Own | Own | Own |
| Track leave requests | Own | Own and team | All |
| View pending approvals | No | Own team | All |
| View company policies | Yes | Yes | Yes |
| View employee directory | No | Direct reports | All |

Managers cannot access employees outside their reporting hierarchy.

No role is permitted to approve or reject its own leave request.

## 12. Authentication Flow

```text
User Login through Authentication CLI
                |
                v
Validate Email and Password
                |
                v
Verify Argon2id Password Hash
                |
                v
Generate JWT Access Token
Generate Refresh Token
                |
                v
Store Session in PostgreSQL
                |
                v
Store Tokens in Protected Local File
                |
                v
User Calls MCP Tool
                |
                v
Validate Access Token and Session
                |
                v
Refresh Token if Required
                |
                v
Validate Role and Resource Ownership
                |
                v
Execute Authorized Business Operation
```

### Authentication Features

- Argon2id password hashing.
- JWT access tokens with a 15-minute expiration.
- Refresh sessions with a seven-day lifetime.
- Refresh token rotation.
- Hashed refresh tokens in PostgreSQL.
- Automatic access token refresh.
- Session revocation during logout.
- Logout from all devices.
- Password change with session revocation.
- Account locking for 15 minutes after five failed login attempts.
- Authentication and authorization audit logging.

Passwords and tokens are not passed as MCP tool arguments.

The current STDIO implementation uses a local authentication CLI and a protected session file. It is designed for a trusted local operating-system user.

## 13. End-to-End MCP Request Flow

Example user request:

> Apply for two days of casual leave next week.

1. The user submits a natural language request to Claude.
2. Claude discovers the available MCP tools.
3. Claude identifies the appropriate leave management tools.
4. Required dates, employee information and reason are collected.
5. Claude invokes the MCP tool.
6. FastMCP receives and validates the tool arguments.
7. SecureToolExecutor retrieves the local authentication session.
8. The authentication layer validates the JWT and session.
9. The authorization layer verifies the user's role and identity.
10. The service layer validates leave dates, policies and available balance.
11. The repository layer performs transactional database operations.
12. PostgreSQL stores the leave request.
13. The server returns a structured response.
14. Claude presents the result to the user.

The MCP server handles business operations. The connected AI assistant handles natural language interpretation and tool selection.

## 14. Leave Request Lifecycle

```text
                 APPLY FOR LEAVE
                        |
                        v
                     PENDING
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      APPROVED       REJECTED      CANCELLED
          |
          v
      CANCELLED
   (Future leave only)
```

### Leave Application

- Validate employee identity.
- Validate leave type.
- Validate requested dates.
- Reject duplicate or conflicting dates.
- Check leave policy restrictions.
- Check available leave balance.
- Create a pending request.
- Reserve the requested leave balance.

### Leave Approval

- Validate manager or administrator permissions.
- Prevent self-approval.
- Verify that the request is pending.
- Deduct the approved leave balance.
- Update the request status to APPROVED.
- Record reviewer information.

### Leave Rejection

- Validate reviewer permissions.
- Require a rejection reason.
- Update the request status to REJECTED.
- Release the pending leave reservation.

### Leave Cancellation

- Verify request ownership.
- Validate the current request status.
- Release pending reservations.
- Restore deducted balances for eligible approved future leave.
- Update the request status to CANCELLED.

### Leave Balance Calculation

```text
Remaining Leave = Allocated Leave
                + Carried Forward Leave
                - Used Leave

Available Leave = Remaining Leave
                - Pending Leave
```

Database row locking and transactions help prevent duplicate requests, concurrent approval conflicts and inconsistent leave balances.

## 15. Prerequisites

Install the following before running the project:

- Python 3.12
- uv
- PostgreSQL
- Git
- Node.js and npm (for MCP Inspector)
- Claude Desktop (optional)

Verify installations:

```bash
python3 --version
uv --version
psql --version
git --version
node --version
npm --version
```

For macOS users, uv and PostgreSQL can be installed using Homebrew:

```bash
brew install uv
brew install postgresql@17
brew services start postgresql@17
```

Ensure PostgreSQL command-line utilities are available in your PATH.

## 16. Installation and Setup

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/my-first-mcp-server.git
cd my-first-mcp-server
```

Replace YOUR_USERNAME with the actual GitHub repository owner.

### Step 2: Install Dependencies

```bash
uv sync
```

This installs the project dependencies using pyproject.toml and uv.lock.

### Step 3: Create the PostgreSQL Database

Ensure the PostgreSQL service is running.

```bash
createdb employee_leave_db
```

The PostgreSQL user must have permission to create and access the database.

### Step 4: Configure Environment Variables

```bash
cp .env.example .env
```

Update the .env file:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/employee_leave_db

JWT_SECRET_KEY=your_generated_secret
```

For a local PostgreSQL installation using Unix socket authentication, the database URL may look like:

```env
DATABASE_URL=postgresql+psycopg://username@/employee_leave_db
```

Replace username and password with your PostgreSQL credentials.

Generate a secure JWT secret:

```bash
uv run python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the generated value into JWT_SECRET_KEY.

Protect the environment file on macOS or Linux:

```bash
chmod 600 .env
```

Never commit the .env file or share generated secrets.

### Step 5: Create Database Tables

```bash
uv run python -c "from src.database import Base, engine; import src.models; Base.metadata.create_all(bind=engine); print('Database tables created successfully')"
```

This creates the ten application tables.

### Step 6: Seed Initial Data

```bash
uv run python -m src.seed_data
```

The seed script populates:

- 50 demonstration employees
- Six departments
- Four leave types
- Leave balances for the current and following year
- Leave policies
- Demonstration holiday records
- Employee reporting relationships

The holiday seed data contains specific demonstration dates. Update the holiday calendar when using the project for other years.

### Step 7: Verify Database Tables

```bash
psql -d employee_leave_db -c "\dt"
```

Verify employee records:

```bash
psql -d employee_leave_db -c "SELECT employee_id, name, email, role FROM employees ORDER BY employee_id;"
```

## 17. Create Authentication Accounts

Employee records and authentication credentials are stored separately.

After seeding the database, create credentials for the demonstration employee, manager and administrator.

Run the following command from the project root:

```bash
uv run python - <<'PY'
from getpass import getpass
from src.auth_service import AuthService

for employee_id in ["EMP001", "EMP004", "EMP005"]:
    print(f"\nCreating credentials for {employee_id}")

    password = getpass("Enter password (minimum 12 characters): ")
    confirm = getpass("Confirm password: ")

    if password != confirm:
        print("Passwords do not match. Skipping.")
        continue

    result = AuthService.create_credentials(
        employee_id=employee_id,
        password=password
    )

    print(result["message"])
PY
```

### Demonstration Accounts

| Employee ID | Name | Role |
|---|---|---|
| EMP001 | Yuvraj | EMPLOYEE |
| EMP004 | Priya Sharma | MANAGER |
| EMP005 | Neha Verma | ADMIN |

Retrieve the corresponding email addresses:

```bash
psql -d employee_leave_db -c "SELECT employee_id, email, role FROM employees WHERE employee_id IN ('EMP001', 'EMP004', 'EMP005');"
```

No default passwords are provided. Each developer must configure their own passwords.

## 18. Authentication CLI

### Login

```bash
uv run python -m src.auth_cli login
```

Enter the registered employee email and configured password.

### Check Current User

```bash
uv run python -m src.auth_cli status
```

### View Active Sessions

```bash
uv run python -m src.auth_cli sessions
```

### Logout

```bash
uv run python -m src.auth_cli logout
```

### Logout From All Devices

```bash
uv run python -m src.auth_cli logout-all
```

### Change Password

```bash
uv run python -m src.auth_cli change-password
```

### View Available Commands

```bash
uv run python -m src.auth_cli --help
```

To switch between employee, manager and administrator accounts, log out of the current account and log in using the desired account.

## 19. Start the MCP Server

From the project root:

```bash
uv run python -m src.server
```

The server uses STDIO transport.

When executed directly, it waits for MCP protocol messages through standard input. This is expected behavior.

Do not enter ordinary text into the server terminal.

For interactive testing, use MCP Inspector or Claude Desktop instead.

## 20. Test Using MCP Inspector

MCP Inspector allows developers to discover and execute MCP tools without requiring an LLM.

### Step 1: Start MCP Inspector

```bash
npx -y @modelcontextprotocol/inspector
```

Open the browser URL displayed in the terminal.

### Step 2: Configure the MCP Connection

| Configuration | Value |
|---|---|
| Transport Type | STDIO |
| Command | uv |
| Arguments | run python -m src.server |
| Working Directory | Absolute project directory path |

Connect to the server.

If the Inspector cannot locate uv, use its absolute executable path.

### Step 3: Authenticate

In a separate terminal:

```bash
uv run python -m src.auth_cli login
```

### Step 4: Execute Tools

Navigate to the Tools section and select a tool.

Example: get_employee_details

```json
{
    "employee_id": "EMP001"
}
```

Example: check_leave_balance

```json
{
    "employee_id": "EMP001",
    "leave_code": "CL"
}
```

Example: apply_for_leave

```json
{
    "employee_id": "EMP001",
    "leave_code": "CL",
    "dates": ["2027-03-01", "2027-03-02"],
    "reason": "Personal work"
}
```

Replace the example dates with valid future working dates that satisfy the configured leave policy.

## 21. Claude Desktop Integration

Claude Desktop can connect to the MCP server and execute business operations through natural language.

### Step 1: Locate the uv Executable

```bash
which uv
```

### Step 2: Locate the Project Directory

```bash
pwd
```

### Step 3: Configure Claude Desktop

On macOS, open:

```text
~/Library/Application Support/Claude/claude_desktop_config.json
```

Add the following MCP server configuration:

```json
{
    "mcpServers": {
        "employee-leave-management": {
            "command": "/absolute/path/to/uv",
            "args": [
                "--directory",
                "/absolute/path/to/my-first-mcp-server",
                "run",
                "python",
                "-m",
                "src.server"
            ]
        }
    }
}
```

Replace both absolute paths with the values obtained earlier.

If the configuration file already contains other MCP servers or preferences, merge this configuration without removing existing entries.

### Step 4: Authenticate

```bash
uv run python -m src.auth_cli login
```

### Step 5: Restart Claude Desktop

Completely quit and reopen Claude Desktop.

Verify that the Employee Leave Management MCP server is connected.

### Step 6: Interact Using Natural Language

Employee queries:

- Show my employee profile.
- What is my available casual leave balance?
- Apply for casual leave next Monday.
- Show my approved leave history.
- Track my latest leave request.
- Cancel my pending leave request.
- Generate my annual leave summary.

Manager queries:

- Show my team members.
- Show all pending leave requests from my team.
- Approve a specific pending leave request.
- Reject a leave request with a reason.
- Generate my team's leave summary.

Administrator queries:

- Show all employees.
- Show pending leave requests across departments.
- Retrieve leave balances for a specific employee.
- Generate leave statistics for the Engineering department.

The authenticated account determines which operations are permitted.

## 22. Example Tool Response

Successful response:

```json
{
    "success": true,
    "message": "Employee details retrieved successfully",
    "data": {
        "employee_id": "EMP001",
        "name": "Yuvraj",
        "department": "Engineering",
        "designation": "Generative AI Engineer",
        "role": "EMPLOYEE",
        "manager_id": "EMP004"
    }
}
```

Unauthorized response:

```json
{
    "success": false,
    "message": "Access denied. Authentication or additional permissions may be required."
}
```

Successful response messages and fields may vary depending on the tool.

## 23. Testing and Validation

The project has been developed with incremental functional and security testing.

### Functional Testing

- Employee retrieval and search
- Leave balance calculation
- Date and holiday validation
- Duplicate leave prevention
- Leave application
- Approval and rejection workflows
- Leave cancellation
- Balance restoration
- Leave history and statistics

### Security Testing

- Password hashing and verification
- Invalid and expired JWT handling
- Refresh token rotation
- Session revocation
- Account locking
- Password changes
- Role-based access restrictions
- Cross-employee access prevention
- Cross-team access prevention
- Employee identity spoofing prevention
- Manager and administrator self-approval prevention

### Concurrency Testing

- Simultaneous leave applications
- Duplicate request prevention
- Concurrent approval operations
- Consistent leave balance deduction

### MCP Integration Testing

- MCP tool registration
- Resource registration
- Prompt registration
- MCP Inspector integration
- Local authentication enforcement
- Employee, manager and administrator access

The current validation includes local scripts and manual integration tests. A dedicated automated pytest suite and CI pipeline are planned.

## 24. Troubleshooting

### Database Connection Failed

Verify PostgreSQL is running and DATABASE_URL is configured correctly.

### Authentication Required

Log in using:

```bash
uv run python -m src.auth_cli login
```

### Access Denied

Check the authenticated account:

```bash
uv run python -m src.auth_cli status
```

Ensure the account has the required role and resource permissions.

### MCP Server Appears Idle

The STDIO server waits for protocol messages. Connect through an MCP client instead of typing into its terminal.

### MCP Server Not Connected in Claude

Verify the absolute uv path, project directory, configuration syntax and installed dependencies. Restart Claude Desktop after configuration changes.

### Leave Application Rejected

Verify the requested dates, available balance, holiday calendar, existing requests and applicable leave policy.

## 25. Current Limitations

- The server currently uses local STDIO transport.
- Local authentication is designed for a trusted operating-system user.
- Remote MCP OAuth authentication is not yet implemented.
- Public multi-user deployment is not yet supported.
- Automatic annual leave carry-forward processing is not implemented.
- The demonstration holiday calendar requires periodic updates.
- Additional security hardening and automated regression testing are required before production deployment.

## 26. Future Enhancements

- Streamable HTTP transport for remote MCP access
- OAuth-based remote MCP authentication
- Multi-user session isolation
- Docker and Docker Compose
- Cloud deployment
- Web-based employee and manager dashboards
- Automated employee account provisioning
- Email notifications for leave requests
- Automatic leave carry-forward processing
- Database migrations using Alembic
- Rate limiting and enhanced security monitoring
- Automated testing using pytest
- GitHub Actions CI/CD pipeline
- Integration with enterprise HR management systems

## 27. Learning Outcomes

This project demonstrates practical implementation of:

- Model Context Protocol architecture
- LLM tool calling and tool discovery
- MCP tools, resources and prompts
- AI-assisted enterprise workflows
- Python backend development
- Layered application architecture
- PostgreSQL database integration
- SQLAlchemy ORM
- JWT authentication
- Role-based access control
- Session lifecycle management
- Database transactions and concurrency control
- Security audit logging
- MCP client integration

## 28. Author

**Yuvraj Rathod**

Generative AI Engineer

Areas of interest:

- Generative AI
- Large Language Models
- Model Context Protocol
- Agentic AI
- Retrieval-Augmented Generation
- Python Backend Development

---

This project is developed for educational, portfolio and demonstration purposes. It demonstrates how AI assistants can securely interact with structured enterprise business operations through the Model Context Protocol.