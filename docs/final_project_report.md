# Final Project Report – Calibo AI Academy Attendance & Leave Tracking System

## 1. Executive Summary
The **Calibo AI Academy – Attendance and Leave Tracking System** is a full-stack, responsive, role-based web application built with **HTML5/CSS3/Vanilla JavaScript**, **Python Flask RESTful APIs**, and **MySQL 8.0+ (SQLAlchemy ORM + PyMySQL)**. It implements the complete 22-page Business Requirement Document (BRD), including academy master management, historical batch transfers, daily attendance with audit logging, leave submission and approval workflows with automatic attendance synchronization, exact BRD percentage calculations, interactive calendars, and CSV/Excel reporting.

## 2. Technology Stack
- **Frontend:** HTML5, CSS3 custom responsive design system, Vanilla JavaScript, pure SVG interactive charts (zero CDN dependencies).
- **Backend:** Python 3, Flask 3, SQLAlchemy 2 ORM, Flask-SQLAlchemy, `openpyxl`, `python-dotenv`.
- **Database:** MySQL 8.0+ (InnoDB, `utf8mb4`), 14 normalized relational tables with PKs, FKs, unique constraints, and indexes.
- **Security:** `werkzeug.security` salted password hashing, `HttpOnly`/`SameSite=Lax` sessions, CSRF protection headers, strict RBAC & object-level authorization, file magic-byte upload validation, CSV formula injection neutralization.

## 3. Core Business Logic Highlights
- **Exact BRD Attendance Formula:** `((Present + Late) / (Total Working Days − Approved Leave)) × 100` (with configurable Late policy and zero-division safety). Verified on BRD example: `(16 + 2) / (22 − 2) × 100 = 90.0%`.
- **Leave-to-Attendance Sync:** Approving a pending leave writes an immutable `leave_approvals` record, marks covered working days as `on_leave` in `attendance`, protects those rows from accidental trainer overwrites, notifies the learner, and triggers recalculated percentages.
- **Historical Batch Transfers:** Transferring a learner closes the old `learner_batches` assignment (`end_date`, `is_active=0`) and inserts a new active assignment while retaining all prior attendance under the original `batch_id`.
- **Auditability:** Every attendance correction logs actor, timestamp, previous value, new value, and mandatory reason in `attendance_audit_logs`.

## 4. Architecture & Deliverables
See:
- [BRD Requirement Checklist](brd_requirement_checklist.md)
- [Architecture & UML Diagrams (Use Case, DFD, ER)](architecture.md)
- [Database Documentation](database_documentation.md)
- [REST API Documentation](api_documentation.md)
- [UI Wireframes](ui_wireframes.md)
- [Testing Documentation](testing_documentation.md)

## 5. Verification Status
Full automated test results and MySQL execution status are recorded in the final conversation summary once the test suite runs against the configured database environment.
