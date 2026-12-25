# Database Documentation – Calibo AI Academy

**DBMS:** MySQL 8.0+ (InnoDB, `utf8mb4_unicode_ci`)  
**ORM:** SQLAlchemy 2.0 via `Flask-SQLAlchemy` + `PyMySQL`  
**DDL Scripts:** [`database/schema.sql`](../database/schema.sql) and [`database/init_db.sql`](../database/init_db.sql)

## Normalized Tables (14 Total)

| # | Table | Purpose | Key Constraints |
|---|---|---|---|
| 1 | `users` | Login credentials, role (`admin`/`trainer`/`learner`), active status | `PK(id)`, `UNIQUE(username)`, `UNIQUE(email)` |
| 2 | `trainers` | Trainer profile & unique trainer code | `PK(id)`, `UNIQUE(user_id)`, `UNIQUE(trainer_code)`, `FK(user_id → users.id)` |
| 3 | `learners` | Learner profile & unique learner code | `PK(id)`, `UNIQUE(user_id)`, `UNIQUE(learner_code)`, `FK(user_id → users.id)` |
| 4 | `batches` | Training batches, courses, schedule, status | `PK(id)`, `UNIQUE(batch_code)`, `UNIQUE(batch_name)` |
| 5 | `trainer_batches` | Many-to-many trainer ↔ batch assignments | `PK(id)`, `UNIQUE(trainer_id, batch_id)`, FKs to `trainers` & `batches` |
| 6 | `learner_batches` | Learner enrollment & batch transfer history | `PK(id)`, FKs to `learners` & `batches`, index `(learner_id, is_active)` |
| 7 | `leave_applications` | Learner leave requests & uploaded doc metadata | `PK(id)`, FKs to `learners`, `batches`, `users(reviewed_by)` |
| 8 | `leave_approvals` | Immutable decision history (approved/rejected/cancelled) | `PK(id)`, FKs to `leave_applications`, `users` |
| 9 | `attendance` | Daily attendance records per learner, batch, date | `PK(id)`, `UNIQUE(learner_id, batch_id, attendance_date)` |
| 10 | `attendance_audit_logs` | Audit trail of every attendance change | `PK(id)`, FKs to `attendance`, `users` |
| 11 | `holidays` | Academy/national holidays & non-working days | `PK(id)`, `UNIQUE(holiday_date)` |
| 12 | `notifications` | User alerts & read tracking | `PK(id)`, `FK(user_id → users.id)` |
| 13 | `system_settings` | Admin-configurable policies | `PK(setting_key)` |
| 14 | `password_reset_tokens` | Hashed expiring tokens for password recovery | `PK(id)`, `UNIQUE(token_hash)`, `FK(user_id → users.id)` |

## Integrity & Historical Preservation

1. **No Duplicate Attendance**: Enforced physically in MySQL via `uq_attendance_learner_batch_date` on `(learner_id, batch_id, attendance_date)`.
2. **Historical Batch Transfers**: On transfer, the active `learner_batches` row is closed (`is_active = 0`, `end_date = effective_date - 1 day`) and a new active row is inserted. Existing `attendance` rows keep their original `batch_id`.
3. **Attendance Audit Trail**: Every manual or leave-triggered modification logs `previous_status`, `new_status`, `previous_remarks`, `new_remarks`, `changed_by`, `reason`, `source`, and `changed_at`.
4. **Safe Deletions**: Master accounts use soft deactivation (`status = 'inactive'`, `is_active = 0`) so historical attendance and leave records are never orphaned.
