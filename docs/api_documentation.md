# REST API Documentation – Calibo AI Academy

All mutating API requests (`POST`, `PUT`, `PATCH`, `DELETE`) require a valid session cookie and `X-CSRF-Token` header (except `/api/auth/login`, `/api/auth/forgot-password`, and `/api/auth/reset-password`).

## Authentication (`/api/auth`)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/api/auth/login` | Public | Sign in with `identifier` (email or username) + `password`. Returns user + `csrf_token`. |
| `POST` | `/api/auth/logout` | Session | Clears server session. |
| `GET` | `/api/auth/me` | Session | Returns authenticated user profile & fresh `csrf_token`. |
| `POST` | `/api/auth/change-password` | Session | Changes password after verifying `current_password`. |
| `POST` | `/api/auth/forgot-password` | Public | Generates expiring hashed reset token. |
| `POST` | `/api/auth/reset-password` | Public | Resets password with valid token. |

## Common Endpoints (`/api`)

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` / `PUT` | `/api/profile` | Session | View or update own profile (`full_name`, `phone`, trainer `specialization`). |
| `GET` | `/api/notifications` | Session | Lists user notifications + `unread_count`. |
| `POST` | `/api/notifications/<id>/read` | Session | Marks one notification read. |
| `POST` | `/api/notifications/read-all` | Session | Marks all notifications read. |
| `GET` | `/api/holidays` | Session | Lists configured holidays (`?year=YYYY`). |
| `GET` | `/api/settings/public` | Session | Returns non-sensitive academy policies. |
| `GET` | `/api/leaves/<id>/document` | Owner / Assigned Trainer / Admin | Authorized download of leave supporting document. |

## Admin Endpoints (`/api/admin` – Role: `admin`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/admin/dashboard?months=6\|12` | Academy KPIs, attendance trend, pending leaves, batches overview. |
| `GET` / `POST` | `/api/admin/batches` | List (searchable/filterable) or create batches. |
| `PUT` | `/api/admin/batches/<id>` | Update batch details. |
| `PATCH` | `/api/admin/batches/<id>/status` | Activate / complete / deactivate a batch. |
| `GET` | `/api/admin/batches/<id>/learners` | List active learners in a batch. |
| `GET` / `POST` | `/api/admin/trainers` | List or add trainers. |
| `PUT` | `/api/admin/trainers/<id>` | Update trainer or toggle active/inactive. |
| `GET` / `POST` | `/api/admin/learners` | Paginated search/filter list or register learner. |
| `GET` / `PUT` | `/api/admin/learners/<id>` | Fetch learner with batch history, or update. |
| `GET` / `POST` | `/api/admin/assignments/trainers` | List active assignments or assign trainer to batch. |
| `DELETE` | `/api/admin/assignments/trainers/<id>` | Remove trainer from batch. |
| `GET` / `POST` | `/api/admin/assignments/learners` | List assignments/history or assign/transfer learner atomically. |
| `GET` | `/api/admin/attendance/sheet?batch_id=&date=` | Load editable batch attendance sheet. |
| `GET` | `/api/admin/attendance` | Filterable/paginated attendance records. |
| `POST` | `/api/admin/attendance/mark` | Save attendance sheet records. |
| `PUT` | `/api/admin/attendance/<id>` | Audit-logged attendance correction (mandatory `reason`). |
| `GET` | `/api/admin/attendance/audit-logs` | View attendance correction audit trail. |
| `GET` | `/api/admin/leaves` | Filter leave applications (`status`, `batch_id`, `learner_id`, `date`). |
| `POST` | `/api/admin/leaves/<id>/review` | Approve or reject pending leave with remarks. |
| `GET` / `POST` | `/api/admin/holidays` | List or add holidays. |
| `DELETE` | `/api/admin/holidays/<id>` | Delete a holiday. |
| `GET` / `PUT` | `/api/admin/settings` | Read or update academy policies. |

## Trainer Endpoints (`/api/trainer` – Role: `trainer`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/trainer/dashboard` | Assigned batch KPIs, today's donut breakdown, pending leaves. |
| `GET` | `/api/trainer/batches` | List ONLY assigned batches. |
| `GET` | `/api/trainer/batches/<id>/learners` | Learner roster (403 if not assigned). |
| `GET` | `/api/trainer/attendance/sheet?batch_id=&date=` | Attendance sheet (403 if not assigned). |
| `POST` | `/api/trainer/attendance/mark` | Mark/edit within Admin correction window; approved leaves locked. |
| `GET` | `/api/trainer/attendance/history` | Attendance history for assigned batches only. |
| `GET` | `/api/trainer/leaves` | Leave requests from assigned batches. |
| `POST` | `/api/trainer/leaves/<id>/review` | Approve/reject if authorized by `leave_approval_authority`. |

## Learner Endpoints (`/api/learner` – Role: `learner`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/learner/dashboard` | Personal attendance summary, recent history, pending count. |
| `GET` | `/api/learner/attendance?year=&month=` | Personal attendance summary and records. |
| `GET` | `/api/learner/calendar?year=&month=` | Day-by-day color status array with holidays, weekends & pending dot. |
| `GET` / `POST` | `/api/learner/leaves` | View history or apply (JSON or `multipart/form-data` with optional `document`). |
| `GET` | `/api/learner/leaves/<id>` | Details for own leave application. |
| `POST` | `/api/learner/leaves/<id>/cancel` | Cancel own pending leave request. |

## Reports & Exports (`/api/reports`)

Append `&export=csv` or `&export=xlsx` to any report endpoint to download a formatted CSV (formula-injection protected) or styled Excel workbook.

- `GET /api/reports/daily?batch_id=&date=YYYY-MM-DD` (Admin / Assigned Trainer)
- `GET /api/reports/monthly?batch_id=&year=YYYY&month=M` (Admin / Assigned Trainer)
- `GET /api/reports/individual?learner_id=&year=&month=` (Admin / Assigned Trainer / Owning Learner)
- `GET /api/reports/batch-wise?year=&month=` (Admin / Trainer — scoped to assigned batches)
