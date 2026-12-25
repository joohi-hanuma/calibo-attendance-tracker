# Testing Documentation – Calibo AI Academy

## Automated Test Suite (`tests/`)

| Test File | Coverage |
|---|---|
| `tests/test_attendance_calc.py` | BRD Section 5.6 formula verification (22 total, 16 present, 2 late, 2 absent, 2 approved leave = 20 countable = 90.0%), division-by-zero protection, `late_counts_as_present=false` policy toggle. |
| `tests/test_auth_rbac.py` | Login/logout, invalid password rejection, deactivated user rejection, CSRF enforcement, role-based 403 restrictions (learner blocked from admin/trainer APIs; trainer blocked from unassigned batches), forgot/reset password token flow. |
| `tests/test_admin_workflows.py` | Batch CRUD & activation/deactivation, trainer & learner creation, multi-batch trainer assignment, atomic learner batch transfer preserving `learner_batches` history, holiday management, policy settings updates. |
| `tests/test_trainer_attendance.py` | Attendance marking, duplicate prevention (`uq_attendance_learner_batch_date`), inactive/unassigned learner rejection, trainer edit window enforcement, approved leave lock protection, Admin audit-logged correction (`attendance_audit_logs`). |
| `tests/test_leave_workflow.py` | Full-day/half-day leave submission, overlapping approved & pending leave rejection, learner self-approval blocked, learner cancel pending only, approved leave automatic sync to `attendance`, `admin_only` approval authority toggle, file upload magic-byte check & authorized download. |
| `tests/test_reports_exports.py` | Daily, monthly, individual, and batch-wise report accuracy, role scoping, CSV export (with formula-injection neutralization), Excel `.xlsx` binary validity. |

## Manual Verification Checklist

- [ ] Login with Admin, Trainer, and Learner quick-fill cards.
- [ ] Admin Dashboard displays accurate KPIs, trend chart, donut ring, pending leaves, and batches overview.
- [ ] Admin transfers a learner between batches and confirms old assignment & attendance remain visible in History.
- [ ] Trainer marks attendance and sees approved leave rows locked as `On Leave`.
- [ ] Admin corrects an attendance record with mandatory reason and verifies entry in Audit Logs.
- [ ] Learner applies for leave with optional PDF/PNG attachment, trainer/admin approves it, learner calendar turns blue (`On Leave`), percentage updates automatically.
- [ ] Export Monthly and Batch-wise reports to CSV and Excel and open both files.
- [ ] Test responsive layout at desktop (1440px), tablet (900px), and mobile (390px) widths.
