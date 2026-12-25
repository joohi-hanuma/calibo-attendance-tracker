# BRD Requirement Checklist – Calibo AI Academy

**Source Document:** Business Requirement Document (BRD) – Calibo AI Academy Attendance and Leave Tracking System (22 pages)

## 1. Functional Requirements (FR-01 to FR-20)

| ID | Requirement | Priority | Status | Implementation Location |
|---|---|---|---|---|
| FR-01 | User authentication and login (plus logout, forgot/reset/change password, profile) | High | Planned | `app/auth.py`, `app/routes/auth_api.py`, `login.html`, `forgot_password.html` |
| FR-02 | Role-based access control (`admin`, `trainer`, `learner`) | High | Planned | `app/auth.py` decorators + object-level checks in all API routes |
| FR-03 | Admin dashboard (8 KPIs, trend chart, overall %, pending leaves, batches overview, quick actions) | High | Planned | `app/routes/admin_api.py`, `app/static/js/admin.js`, `admin.html` |
| FR-04 | Batch management (CRUD, active/completed/inactive, view learners) | High | Planned | `app/routes/admin_api.py` `/api/admin/batches` |
| FR-05 | Trainer management (add, view, update, activate/deactivate) | High | Planned | `app/routes/admin_api.py` `/api/admin/trainers` |
| FR-06 | Learner management (register, view, update, activate/deactivate, transfer batch preserving history) | High | Planned | `app/routes/admin_api.py` `/api/admin/learners` |
| FR-07 | Trainer-batch assignment (multi-batch, multi-trainer support) | High | Planned | `trainer_batches` table & `/api/admin/assignments/trainers` |
| FR-08 | Learner-batch assignment (single active batch, historical tracking) | High | Planned | `learner_batches` table & `/api/admin/assignments/learners` |
| FR-09 | Daily attendance marking (`present`, `absent`, `late`, `on_leave`) | High | Planned | `app/services/attendance_service.py`, `app/routes/trainer_api.py`, `admin_api.py` |
| FR-10 | Attendance correction with audit logging & trainer correction window | Medium | Planned | `attendance_audit_logs` table, `attendance_service.py` |
| FR-11 | Learner leave application (full/half day, date range, reason, optional document) | High | Planned | `app/services/leave_service.py`, `app/routes/learner_api.py` |
| FR-12 | Leave approval/rejection with remarks & configurable authority | High | Planned | `leave_approvals` table, `leave_service.py`, `system_settings` |
| FR-13 | Leave application history & cancel pending | High | Planned | `app/routes/learner_api.py`, `trainer_api.py`, `admin_api.py` |
| FR-14 | Daily attendance reports | High | Planned | `app/services/report_service.py`, `app/routes/reports_api.py` |
| FR-15 | Monthly attendance reports | High | Planned | `app/services/report_service.py`, `app/routes/reports_api.py` |
| FR-16 | Attendance percentage calculation (exact BRD formula + configurable late rule) | High | Planned | `app/services/attendance_service.py` |
| FR-17 | Individual learner reports | High | Planned | `app/services/report_service.py`, `app/routes/reports_api.py` |
| FR-18 | Batch-wise attendance reports | High | Planned | `app/services/report_service.py`, `app/routes/reports_api.py` |
| FR-19 | Notifications (leave submitted, approved, rejected, cancelled, batch transfer) | Medium | Planned | `notifications` table, `app/services/notification_service.py` |
| FR-20 | Excel (`.xlsx`) and CSV (`.csv`) report export | Medium | Planned | `app/services/report_service.py`, `app/routes/reports_api.py` |

## 2. Business Rules Checklist (BRD Section 10)

| # | Rule | Enforcement Mechanism |
|---|---|---|
| 1 | Every user must have a unique login account | `UNIQUE` constraints on `users.username` and `users.email` |
| 2 | A learner can belong to one active batch at a time | Service-layer check + atomic transfer closing old `learner_batches` row (`is_active=0`, `end_date`) before inserting new active row |
| 3 | A batch can contain multiple learners | `learner_batches` many-to-one mapping |
| 4 | A trainer can be assigned to multiple batches | `trainer_batches` junction table with `UNIQUE(trainer_id, batch_id)` |
| 5 | A batch can have multiple trainers if permitted by Admin | `trainer_batches` allows multiple active trainers per batch |
| 6 | Attendance must be unique for each learner, batch, and date | `UNIQUE(learner_id, batch_id, attendance_date)` DB constraint + upsert guard |
| 7 | Attendance marked only for active learners assigned to that batch on that date | Validated against `learners.status`, `users.is_active`, and `learner_batches` date range |
| 8 | Leave applications must be submitted by authenticated learners | `@roles_required('learner')` on `/api/learner/leaves` |
| 9 | Leave applications must be approved/rejected by authorized users | Checked against `system_settings.leave_approval_authority` and trainer batch assignment |
| 10 | Approved leave must automatically update attendance | `approve_leave()` creates/updates `attendance` rows to `on_leave` in the same DB transaction |
| 11 | Pending leave must not automatically be treated as approved leave | Pending rows never alter `attendance` or denominator; surfaced as pending count |
| 12 | Learners must not be able to modify attendance | Backend RBAC blocks all learner write access to attendance |
| 13 | Trainers must not access batches not assigned to them | `is_trainer_assigned_to_batch()` checked on every trainer endpoint |
| 14 | Admin can access all batches and attendance records | `@roles_required('admin')` grants full academy scope |
| 15 | Attendance percentages recalculated when attendance or leave changes | Dynamic computation from authoritative `attendance`, `holidays`, and `learner_batches` data |
| 16 | Historical records maintained when a learner changes batches | Old `learner_batches` rows preserved with `end_date`; old `attendance` keeps original `batch_id` |
| 17 | Prevent duplicate attendance and overlapping approved leave requests | DB unique key + date-range overlap query on `leave_applications` |
| 18 | Every attendance correction recorded in audit log | `attendance_audit_logs` stores `previous_status`, `new_status`, `changed_by`, `reason`, `changed_at` |

## 3. Non-Functional Requirements (BRD Section 8)

1. **Security:** Salted password hashing (`werkzeug.security`), `HttpOnly`/`SameSite=Lax` sessions, CSRF protection, strict RBAC, parameterized ORM queries, file upload validation (extension, magic bytes, size limit, UUID naming), CSV formula neutralization.
2. **Performance:** Proper MySQL indexes on dates, foreign keys, status columns; paginated APIs.
3. **Usability:** Clean responsive UI matching the Calibo AI Academy design reference, accessible modals, confirmation dialogs, toast feedback.
4. **Scalability:** Normalized relational schema supporting many batches, trainers, and thousands of learners.
5. **Data Integrity:** Foreign keys, `UNIQUE` constraints, transactional updates for transfers and leave approvals.
6. **Maintainability:** Modular Flask blueprint + service layer architecture.
7. **Validation:** Client-side HTML5/JS validation + authoritative server-side validation.
8. **Auditability:** `attendance_audit_logs` and `leave_approvals` tables with actor and timestamps.

## 4. Documented Clarifications / Defaults (Configurable by Admin)

Where the BRD delegates policy to Admin configuration, the system provides runtime settings in `system_settings`:

- **`leave_approval_authority`**: Default `'both'` (both Admin and assigned Trainer may approve/reject); can be toggled to `'admin_only'`.
- **`attendance_correction_days`**: Default `7` days window for Trainers to edit attendance; Admin can correct any date with reason.
- **`late_counts_as_present`**: Default `'true'` (Late counts as attended per BRD Section 5.6 example).
- **`allow_past_date_leave`**: Default `'true'` (Learners can apply for past dates up to `max_past_leave_days` = 14); can be disabled by Admin.
- **`weekly_off_days`**: Default `'5,6'` (Saturday & Sunday, Python weekday numbers, yielding ~22 working days/month matching the BRD example).
- **Half-day leave weight**: Treated as `0.5` day deduction from countable working days (or marked `on_leave` with `half_day_session` note if full-day isn't overridden).
- **Forgot password delivery**: Since no external SMTP server is required for local academic demos, `/api/auth/forgot-password` generates a secure expiring reset token stored in `password_reset_tokens` (hashed) and displays the reset link directly on-screen when `DEMO_RESET_LINKS=true` in `.env`.
