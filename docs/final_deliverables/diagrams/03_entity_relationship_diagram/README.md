# 03 – Entity Relationship Diagram (ER Diagram)

Generated programmatically from [`database/schema.sql`](../../../../database/schema.sql) and verified 1:1 against [`app/models.py`](../../../../app/models.py).

- **Total Tables:** 14
- **Total Foreign Keys:** 22
- **Storage Engine / Charset:** InnoDB, `utf8mb4_unicode_ci` (MySQL 8.0+)

## Files in This Folder
| File | Description |
|---|---|
| `er_diagram.svg` | Scalable vector ER diagram (ISO A4 Landscape, `2000 × 1414`) |
| `er_diagram.png` | High-resolution PNG (4000 × 2828 px, 2× scale) |
| `er_diagram.pdf` | Print-ready vector A4 Landscape PDF |
| `er_diagram.mmd` | Editable Mermaid `erDiagram` source |
| `er_diagram.puml` | Editable PlantUML crow's-foot source |

## Foreign Key & Cardinality Reference
| Foreign Key Column | References | Cardinality | ON DELETE / ON UPDATE |
|---|---|---|---|
| `trainers.user_id` | `users.id` | 1 : 0..1 | `RESTRICT` / `CASCADE` |
| `learners.user_id` | `users.id` | 1 : 0..1 | `RESTRICT` / `CASCADE` |
| `trainer_batches.trainer_id` | `trainers.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `trainer_batches.batch_id` | `batches.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `learner_batches.learner_id` | `learners.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `learner_batches.batch_id` | `batches.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `leave_applications.learner_id` | `learners.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `leave_applications.batch_id` | `batches.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `leave_applications.reviewed_by` | `users.id` | 1 : 0..* | `SET NULL` / `CASCADE` |
| `leave_approvals.leave_application_id` | `leave_applications.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `leave_approvals.reviewer_id` | `users.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `attendance.learner_id` | `learners.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `attendance.batch_id` | `batches.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `attendance.leave_application_id` | `leave_applications.id` | 1 : 0..* | `SET NULL` / `CASCADE` |
| `attendance.marked_by` | `users.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `attendance.updated_by` | `users.id` | 1 : 0..* | `SET NULL` / `CASCADE` |
| `attendance_audit_logs.attendance_id` | `attendance.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `attendance_audit_logs.changed_by` | `users.id` | 1 : 0..* | `RESTRICT` / `CASCADE` |
| `holidays.created_by` | `users.id` | 1 : 0..* | `SET NULL` / `CASCADE` |
| `notifications.user_id` | `users.id` | 1 : 0..* | `CASCADE` / `CASCADE` |
| `system_settings.updated_by` | `users.id` | 1 : 0..* | `SET NULL` / `CASCADE` |
| `password_reset_tokens.user_id` | `users.id` | 1 : 0..* | `CASCADE` / `CASCADE` |

## Composite Unique Constraints
- `trainer_batches`: `UNIQUE (trainer_id, batch_id)` (`uq_trainer_batch`)
- `attendance`: `UNIQUE (learner_id, batch_id, attendance_date)` (`uq_attendance_learner_batch_date`)

## Noted Schema Discrepancy (Unmodified per Instructions)
- `database/schema.sql` currently specifies database name **`calibo_attendance_new`**, whereas `app/config.py`, `database/init_db.sql`, and `scripts/init_db.py` default to **`calibo_attendance`**. Verify `DB_NAME` in `.env` matches the intended MySQL database name.
- Business rule "a learner can belong to only one active batch at a time" is enforced atomically in application logic (`app/routes/admin_api.py`), not by a MySQL generated-column partial unique index.
