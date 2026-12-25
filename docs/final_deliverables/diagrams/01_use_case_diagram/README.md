# 01 – UML Use Case Diagram

## Overview
Illustrates all three actors (**Admin**, **Trainer**, **Learner**), their strict role-based permission boundaries, and the 31 functional use cases defined in the **Calibo AI Academy Attendance and Leave Tracking System BRD** (Sections 3–7, 10–12) and implemented across the Flask blueprints (`app/routes/*.py`).

## Files in This Folder
| File | Description |
|---|---|
| `use_case_diagram.svg` | Scalable vector source graphic (ISO A4 Landscape) |
| `use_case_diagram.png` | High-resolution raster export (3200 × 2262 px, 2× scale) |
| `use_case_diagram.pdf` | Print-ready vector A4 Landscape PDF |
| `use_case_diagram.puml` | Editable PlantUML source |
| `use_case_diagram.mmd` | Editable Mermaid source |

## Key UML Relationships & Rules
- **Common Use Cases (`UC-01` to `UC-05`)**: Accessible to all authenticated roles (RBAC session cookies + CSRF protection).
- **`«include»` (Mandatory)**:
  - `UC-19 Approve / Reject Leave` includes `UC-20 Sync Approved Leave to Attendance` (marks covered working days as `on_leave`).
  - `UC-17`, `UC-20`, and `UC-14` include `UC-21 Recalculate Attendance %` using the BRD formula `((Present + Late) / (Total Working Days − Approved Leave)) × 100`.
- **`«extend»` (Optional)**:
  - `UC-25 Upload Supporting Document` optionally extends `UC-24 Apply for Leave` (PDF/JPG/PNG, validated by extension + magic bytes).
  - `UC-31 Export Report (CSV / Excel)` extends `UC-28`, `UC-29`, and `UC-30`.
- **Permission Boundaries**:
  - **Trainers** can access only assigned batches, cannot create/delete batches or users, cannot forge `on_leave` without an approved leave, and can approve/reject leaves only when `system_settings.leave_approval_authority = 'both'`.
  - **Learners** can access only their own attendance, calendar, leave applications, and individual report. They cannot modify attendance, approve leaves, or cancel already decided requests.
