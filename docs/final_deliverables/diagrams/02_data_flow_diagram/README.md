# 02 – Data Flow Diagrams (DFD)

Standard **Gane-Sarson** Data Flow Diagrams illustrating the Calibo AI Academy – Attendance and Leave Tracking System across three levels of abstraction.

## Diagrams Included
| Base Name | Level | Scope |
|---|---|---|
| `dfd_level0_context` | **Level 0 (Context)** | Single system process (`0`) showing all data exchanges with `Admin`, `Trainer`, and `Learner`. |
| `dfd_level1_overview` | **Level 1 (System Overview)** | Decomposes Process `0` into 6 core processes (`1.0`–`6.0`), 6 MySQL data stores (`D1`–`D6`), and `uploads/` (`FS`). |
| `dfd_level2_attendance` | **Level 2 (Attendance)** | Decomposes Process `3.0` (`3.1`–`3.6`): RBAC scope check, active learners & leave locks, status/window/half-day validation, upsert, audit log, and BRD formula engine. |
| `dfd_level2_leave` | **Level 2 (Leave)** | Decomposes Process `4.0` (`4.1`–`4.6`): policy & overlap check, magic-byte document validation, pending creation, reviewer authority check, decision trail, and automatic `on_leave` sync. |

Each diagram is provided as **SVG**, **high-res PNG**, **A4 Landscape PDF**, **Mermaid (`.mmd`)**, and **PlantUML (`.puml`)**.

## Notation Key
- **Rectangle with accent top bar**: External Entity (`Admin`, `Trainer`, `Learner`)
- **Rounded rectangle with numbered header**: Process (`0`, `1.0`, `3.1`, …)
- **Open-right rectangle with ID strip**: Data Store (`D1`–`D6`, `FS`)
- **Directional arrow with pill label**: Data Flow packet

## Alignment With Implementation
- `Process 1.0` enforces Flask session cookies, `session_version`, CSRF token header (`X-CSRF-Token`), and per-route RBAC.
- `Process 3.3` enforces active batch status, trainer correction window, no future dates, and blocks trainers from manually marking `on_leave` without an approved leave.
- `Process 3.6` implements BRD Section 5.6: `((Present + Late) / (Total Working Days − Approved Leave)) × 100`, respecting `system_settings.late_counts_as_present` and `half_day_other_status`.
- `Process 4.2` cleans up orphaned files from `uploads/` if the database transaction rolls back.
