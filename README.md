# IT Asset Register Application -Link = http://4.222.217.169:8000

## ERD DIAGRAM FOR DATABASE TABLES - IMG-20261223-WA0754.jpg

## 1. Project Overview

The IT Asset Register is a web application built with Python and FastAPI. It allows an organisation to capture and manage IT assets, submit them for approval and keep track of their status.

The system supports different asset types, configurable fields, user roles, approval processes, audit records and email reminders for submissions waiting for approval.

PostgreSQL is used to store the application data, with SQLAlchemy handling database operations.

## 2. Key Features

- User login and secure password storage.
- Separate Capturer and Approver roles.
- IT asset registration and management.
- Configurable asset types and fields.
- Asset submission and approval.
- Rejection with a reason.
- Editing and resubmission of rejected assets.
- Approval history and audit records.
- Asset register with search and filters.
- Vendor and branch management.
- Email reminders for outstanding approvals.
- Scheduled reminder checks.
- Database migrations using Alembic.
- Automated tests using pytest.

## 3. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Frontend | HTML, CSS, Bootstrap, Jinja2 |
| Authentication | Session-based authentication |
| Password hashing | Argon2 |
| Email | SMTP |
| Background scheduling | APScheduler |
| Testing | pytest |
| Database driver | Psycopg 3 |

## 4. User Roles

### Capturer

Capturers can:

- Register new IT assets.
- Enter general and asset-specific details.
- Submit assets for approval.
- View their own submissions.
- Edit and resubmit rejected assets.
- Check the status of their submissions.

### Approver

Approvers can:

- View assets waiting for approval.
- Review submitted asset information.
- Approve or reject submissions.
- Provide a reason when rejecting an asset.
- View approval-related records.

Capturers are not allowed to approve their own submissions.

## 5. Project Structure

```text
AssetRegisterApp/
│
├── app/
│   ├── database/
│   │   ├── base.py
│   │   ├── connection.py
│   │   ├── create_test_database.py
│   │   └── test_connection.py
│   │
│   ├── models/
│   │   ├── approval_history.py
│   │   ├── asset.py
│   │   ├── asset_attribute.py
│   │   ├── asset_type.py
│   │   ├── attribute_definition.py
│   │   ├── branch.py
│   │   ├── reminder_log.py
│   │   ├── role.py
│   │   ├── user.py
│   │   └── vendor.py
│   │
│   ├── routers/
│   │   ├── asset_router.py
│   │   ├── asset_type_router.py
│   │   ├── auth_router.py
│   │   └── dashboard_router.py
│   │
│   ├── schemas/
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── reminder_scheduler.py
│   │   └── reminder_service.py
│   │
│   ├── static/
│   │   └── css/
│   │
│   ├── templates/
│   ├── main.py
│   └── seed.py
│
├── migrations/
│   └── versions/
│
├── tests/
│   ├── conftest.py
│   ├── test_approval_workflow.py
│   ├── test_asset_validation.py
│   └── test_reminder_workflow.py
│
├── .env.example
├── .gitignore
├── alembic.ini
├── requirements.txt
└── README.md
```

## 6. Installation and Configuration

### Prerequisites

The following software is required:

- Python 3.11 or later.
- PostgreSQL 14 or later.
- Git.
- pip.

### Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd AssetRegisterApp
```

### Create a virtual environment

For Windows PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Install the dependencies

```bash
pip install -r requirements.txt
```

### Configure environment variables

Create a local `.env` file from the example file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and enter the database credentials, application secret and email settings for your environment.

The actual `.env` file should not be committed to Git.

### Environment variables

| Variable | Description |
|---|---|
| APP_NAME | Application name |
| APP_ENV | Application environment |
| DATABASE_URL | PostgreSQL application database connection |
| TEST_DATABASE_URL | PostgreSQL test database connection |
| SECRET_KEY | Secret used for session signing |
| APP_BASE_URL | Application base URL |
| SMTP_HOST | SMTP server |
| SMTP_PORT | SMTP server port |
| SMTP_USERNAME | SMTP account username |
| SMTP_PASSWORD | SMTP account password or app password |
| SMTP_FROM_EMAIL | Sender email address |
| REMINDER_THRESHOLD_MINUTES | Time before a reminder is due |
| REMINDER_CHECK_INTERVAL_MINUTES | How often the scheduler checks for reminders |
| TIMEZONE | Application timezone setting |

The configured timezone is `Africa/Johannesburg`.

## 7. Database Setup

Create the application database in PostgreSQL:

```sql
CREATE DATABASE asset_register_db;
```

Create a separate database for testing:

```sql
CREATE DATABASE asset_register_test_db;
```

Make sure both database connection strings are configured in `.env`.

### Apply database migrations

Run:

```bash
alembic upgrade head
```

This creates the database tables and applies the available schema changes.

### Seed the database

Run:

```bash
python -m app.seed
```

This adds the initial roles, demonstration users, vendors, branch, asset types and their attribute definitions.

## 8. Demonstration Accounts

The seed file creates the following accounts:

| Role | Username | Initial password |
|---|---|---|
| Capturer | capturer | @Pass01 |
| Approver | approver | @Pass01 |

These accounts are intended for testing and demonstration. Their passwords should be changed before the application is used in a production environment.

## 9. Running the Application

Start the application with:

```bash
uvicorn app.main:app --reload
```

Once the server has started, open:

```text
http://127.0.0.1:8000
```

The application also starts the reminder scheduler as part of its application lifespan.

## 10. Dynamic Asset Type Architecture

One of the main design decisions was to allow different asset types to have their own fields without creating a separate database table for every type.

The application uses four main tables for this:

- `asset_types` stores the available asset categories.
- `attribute_definitions` stores the fields configured for each category.
- `assets` stores information shared by all assets.
- `asset_attributes` stores the values entered for the additional fields.

Each attribute definition includes information such as its name, data type, whether it is required, available options and validation rules.

For example, a Laptop can have fields for CPU model, RAM, disk type and operating system. A UPS can have fields for capacity, voltage and battery information.

New asset types and their fields can be added through the application without having to create new database tables.

### Schema design trade-offs

This approach makes the application easier to extend because new asset types can be added without changing the database structure. The attribute definitions also allow different validation rules for different fields.

The main disadvantage is that reporting and searching using these fields requires joins between the asset, asset type, attribute definition and attribute value tables. Although this makes some queries more involved, it provides the flexibility needed for the asset register.

## 11. Example SQL Query

The following query returns approved laptops with less than 8 GB of RAM:

```sql
SELECT
    a.asset_tag,
    a.make,
    a.model,
    aa.value_number AS ram_gb
FROM assets a
JOIN asset_types at
    ON at.asset_type_id = a.asset_type_id
JOIN asset_attributes aa
    ON aa.asset_id = a.asset_id
JOIN attribute_definitions ad
    ON ad.attribute_definition_id = aa.attribute_definition_id
WHERE at.type_name = 'Laptop'
  AND ad.attribute_key = 'ram_gb'
  AND aa.value_number < 8
  AND a.approval_status = 'approved';
```

## 12. Approval Workflow

Assets go through an approval process before appearing in the main register.

The process works as follows:

1. A Capturer registers an asset.
2. The Capturer submits it for approval.
3. The asset is marked as pending approval.
4. An Approver opens the submission and reviews its details.
5. The Approver either approves or rejects it.
6. If rejected, a reason must be provided.
7. The Capturer can make the necessary changes and submit the asset again.
8. The actions are recorded in the approval history.

Assets that are still waiting for approval are not included in the approved asset register.

## 13. Automated Reminder Workflow

APScheduler is used to check for asset submissions that have been waiting for approval for too long.

The reminder service:

- Checks for submissions that have passed the configured waiting period.
- Uses database timestamps to determine how long a submission has been pending.
- Sends reminder emails to the configured Approver.
- Records reminders in the database.
- Uses database uniqueness constraints to avoid sending duplicate reminders for the same period.
- Starts a new reminder cycle when a rejected asset is resubmitted.

The waiting period and scheduler interval can both be changed through the environment configuration.

## 14. Automated Testing

The application uses pytest to test its main functionality.

The tests cover:

- Asset approval and rejection.
- Role-based access.
- Prevention of self-approval.
- CSRF validation.
- Asset field validation.
- Duplicate asset identifiers.
- Dynamic attribute validation.
- Pending approval reminders.
- Duplicate reminder prevention.
- Reminder handling after resubmission.

To run the tests:

```bash
pytest -v
```

The test suite uses a separate PostgreSQL database configured through `TEST_DATABASE_URL`.

## 15. Database Migrations

Alembic is used to keep track of database changes.

To generate a new migration:

```bash
alembic revision --autogenerate -m "describe schema change"
```

To apply migrations:

```bash
alembic upgrade head
```

To check the current migration version:

```bash
alembic current
```

## 16. Security Considerations

The application includes the following security measures:

- Argon2 password hashing.
- Session-based authentication.
- Server-side role checks.
- CSRF protection.
- Environment variables for sensitive configuration.
- Separate application and test databases.
- Database constraints to protect data integrity.

For production use, the application should also be configured with strong secrets, HTTPS, secure session cookies, restricted database permissions and protected email credentials.

## 17. Future Improvements

Some areas that could be added in future versions include:

- Asset depreciation and valuation reports.
- Maintenance and repair tracking.
- A separate approval process for asset disposal.
- More detailed reports and dashboards.
- Exporting asset information to Excel and PDF.
- Integration with organisational login systems.
- Additional reporting across branches.
- Docker Compose deployment.
- More detailed application monitoring and logging.

## 18. Development Workflow

Git is used to manage changes to the project.

The `main` branch is kept for stable changes. New features and updates are developed on separate feature branches and merged into `main` through Pull Requests after testing.

For example, to create a feature branch:

```bash
git switch -c feature/example-change
```

After completing the changes:

```bash
git add .
git commit -m "Describe the change"
git push -u origin feature/example-change
```

A Pull Request can then be created to review and merge the changes into `main`.

---

**Project:** IT Asset Register Application  
**Backend:** Python / FastAPI  
**Database:** PostgreSQL  
**Testing:** pytest  
**Timezone:** Africa/Johannesburg

## Mins Demo Video
https://drive.google.com/file/d/1pOarOmDodL1Xmkj4rf3T9d8Jden4Kezk/view



## ERD DIAGRAM FOR  DATABASE STRUCTURE

