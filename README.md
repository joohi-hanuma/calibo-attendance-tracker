# Calibo AI Academy – Attendance and Leave Tracking System

A complete, responsive, role-based web application built according to the official 22-page **Calibo AI Academy Business Requirement Document (BRD)**.

## Technology Stack
- **Frontend:** HTML5, CSS3 (custom responsive design system), Vanilla JavaScript, pure SVG charts
- **Backend:** Python 3, Flask 3, RESTful APIs
- **Database:** MySQL 8.0+ with SQLAlchemy ORM (`Flask-SQLAlchemy` + `PyMySQL`)
- **Exports:** CSV (formula-injection protected) & Excel (`.xlsx` via `openpyxl`)

## Project Structure
```text
├── app/
│   ├── __init__.py              # Flask app factory, CSRF, security headers, error handlers
│   ├── config.py                # Environment-based MySQL & app configuration
│   ├── extensions.py            # SQLAlchemy db instance & UTC helper
│   ├── models.py                # 14 normalized SQLAlchemy models
│   ├── auth.py                  # Password hashing, sessions, CSRF & RBAC decorators
│   ├── services/                # Core business logic (attendance, leave, reports, settings, alerts)
│   ├── routes/                  # REST API blueprints & HTML page routes
│   ├── static/                  # CSS, Vanilla JS modules, pure SVG logo & charts
│   └── templates/               # Jinja2 templates (Login, Forgot Password, Admin, Trainer, Learner)
├── database/
│   ├── schema.sql               # Full MySQL 8+ DDL schema
│   └── init_db.sql              # Schema + default system_settings
├── scripts/
│   ├── init_db.py               # Python MySQL database & table initializer
│   └── seed_data.py             # Idempotent realistic demo dataset seeder
├── docs/                        # BRD checklist, UML diagrams, DB/API/UI/Test docs & final report
├── tests/                       # Automated pytest suite
├── uploads/                     # Runtime leave supporting documents (git-ignored)
├── run.py                       # Flask application entry point
├── requirements.txt
└── .env.example
```

## Setup Instructions

### 1. Create Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your local **MySQL** credentials and a random `SECRET_KEY`:
```powershell
Copy-Item .env.example .env
```
Edit `.env`:
```env
SECRET_KEY=generate-a-long-random-string
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=calibo_attendance
DB_USER=root
DB_PASSWORD=your_mysql_password
```

### 3. Initialize MySQL Database
**Option A – Python Script (Recommended):**
```powershell
python scripts/init_db.py
```
**Option B – MySQL CLI / Workbench:**
```sql
SOURCE database/init_db.sql;
```

### 4. Seed Demo Data
```powershell
python scripts/seed_data.py
```

### 5. Run the Application
```powershell
python run.py
```
Open **http://127.0.0.1:5000** in your browser.

## Safe Demo Accounts
The login page also includes one-click quick-fill buttons for each role.

| Role | Email | Password | Notes |
|---|---|---|---|
| **Admin** | `admin@calibo.ai` | `Admin@123` | Full academy access |
| **Trainer** | `rahul.trainer@calibo.ai` | `Trainer@123` | Assigned to `DIET Path-1 Batch-1` & `DIET Path-2 Batch-1` |
| **Trainer** | `priya.trainer@calibo.ai` | `Trainer@123` | Assigned to `DIET Path-2 Batch-1` & `DIET Path-2 Batch-2` |
| **Trainer** | `karthik.trainer@calibo.ai` | `Trainer@123` | Assigned to `AI Academy Batch-1` |
| **Learner** | `ritesh.learner@calibo.ai` | `Learner@123` | Sample approved, pending & cancelled leaves |

*(All sample records are fictional demo data — no real personal information is used.)*

## Attendance Calculation Rule (BRD Section 5.6)
```text
Countable Working Days = Total Working Days − Approved Leave Days
Attendance Percentage  = ((Present Days + Late Days) / Countable Working Days) × 100
```
- **BRD Example:** `22` working days, `16` present, `2` late, `2` absent, `2` approved leave → `20` countable days → **90.0%**.
- Admin can toggle whether **Late** counts as attended under **Settings**.
- Division by zero safely returns `0.0%`.

## Running Automated Tests
Set your MySQL test database credentials in `.env` (or `TEST_DATABASE_URL`), then run:
```powershell
pytest -v
```

## Documentation Deliverables
- [BRD Requirement Checklist](docs/brd_requirement_checklist.md)
- [Architecture, Use Case, DFD & ER Diagrams](docs/architecture.md)
- [Database Documentation](docs/database_documentation.md)
- [REST API Documentation](docs/api_documentation.md)
- [UI Wireframes](docs/ui_wireframes.md)
- [Testing Documentation](docs/testing_documentation.md)
- [Final Project Report](docs/final_project_report.md)
