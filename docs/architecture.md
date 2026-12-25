# System Architecture & UML Diagrams

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend (HTML5 / CSS3 / Vanilla JS)"]
        L["Login & Auth UI"]
        AD["Admin Portal"]
        TR["Trainer Portal"]
        LR["Learner Portal"]
    end

    subgraph Backend["Flask Backend (Python)"]
        MW["Session Auth, CSRF & RBAC Middleware"]
        BP["REST API Blueprints"]
        SVC["Business Services Layer"]
        ORM["SQLAlchemy ORM"]
    end

    subgraph Storage["Persistence"]
        DB[("MySQL 8+ Database\n(14 Normalized Tables)")]
        FS["uploads/\n(Validated Documents)"]
    end

    Client -->|HTTPS / JSON + CSRF| MW
    MW --> BP
    BP --> SVC
    SVC --> ORM
    ORM -->|PyMySQL| DB
    SVC --> FS
```

## 2. Use Case Diagram

```mermaid
flowchart TB
    Admin(["Admin"])
    Trainer(["Trainer"])
    Learner(["Learner"])

    subgraph System["Calibo AI Academy – Attendance & Leave Tracking System"]
        UC1["Login / Logout / Profile / Password"]
        UC2["Manage Batches"]
        UC3["Manage Trainers & Learners"]
        UC4["Assign Trainers & Learners / Transfer Batch"]
        UC5["Manage Holidays & Policies"]
        UC6["View Assigned Batches & Learners"]
        UC7["Mark Daily Attendance"]
        UC8["Correct Attendance (Audit Logged)"]
        UC9["Apply for Leave (Full / Half Day)"]
        UC10["Cancel Pending Leave"]
        UC11["Approve / Reject Leave"]
        UC12["View Attendance & Calendar"]
        UC13["Generate & Export Reports (CSV / Excel)"]
        UC14["Receive Notifications"]
    end

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC8
    Admin --> UC11
    Admin --> UC13
    Admin --> UC14

    Trainer --> UC1
    Trainer --> UC6
    Trainer --> UC7
    Trainer --> UC8
    Trainer --> UC11
    Trainer --> UC13
    Trainer --> UC14

    Learner --> UC1
    Learner --> UC9
    Learner --> UC10
    Learner --> UC12
    Learner --> UC13
    Learner --> UC14
```

## 3. Data Flow Diagram (DFD Level 0 – Context & Level 1)

```mermaid
flowchart LR
    A["Admin"] -->|Batch/User Setup, Holidays, Policies, Leave Decisions| P0["Calibo Attendance & Leave System"]
    P0 -->|Academy KPIs, Audit Logs, Reports| A

    T["Trainer"] -->|Daily Attendance, Leave Review & Remarks| P0
    P0 -->|Assigned Batches, Leave Requests, Batch Reports| T

    L["Learner"] -->|Leave Request + Document, Cancel Pending| P0
    P0 -->|Personal Attendance, Calendar, Leave Status, Alerts| L

    P0 <-->|Read / Write| D1[("MySQL Database")]
```

### Level 1 Process Flow

```mermaid
flowchart TD
    U["User"] --> P1["1.0 Auth & RBAC"]
    P1 --> D1[("users / password_reset_tokens")]
    P1 --> P2["2.0 Master Data & Assignments"]
    P2 --> D2[("batches / trainers / learners / *_batches")]
    P1 --> P3["3.0 Attendance Engine"]
    P3 --> D3[("attendance / attendance_audit_logs / holidays")]
    P1 --> P4["4.0 Leave Management"]
    P4 --> D4[("leave_applications / leave_approvals")]
    P4 -->|Approved Leave Sync| P3
    P4 -->|Status Updates| P5["5.0 Notifications"]
    P5 --> D5[("notifications")]
    P3 --> P6["6.0 Reports & Exports (CSV/XLSX)"]
    P4 --> P6
    D2 --> P6
```

## 4. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--o| TRAINERS : "has profile"
    USERS ||--o| LEARNERS : "has profile"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "requests"
    USERS ||--o{ ATTENDANCE : "marks/updates"
    USERS ||--o{ ATTENDANCE_AUDIT_LOGS : "changes"
    USERS ||--o{ LEAVE_APPROVALS : "reviews"

    TRAINERS ||--o{ TRAINER_BATCHES : "assigned to"
    BATCHES ||--o{ TRAINER_BATCHES : "has trainer"

    LEARNERS ||--o{ LEARNER_BATCHES : "enrolled history"
    BATCHES ||--o{ LEARNER_BATCHES : "contains learner"

    LEARNERS ||--o{ ATTENDANCE : "recorded for"
    BATCHES ||--o{ ATTENDANCE : "scoped to"
    LEAVE_APPLICATIONS ||--o{ ATTENDANCE : "sources on_leave"
    ATTENDANCE ||--o{ ATTENDANCE_AUDIT_LOGS : "audited by"

    LEARNERS ||--o{ LEAVE_APPLICATIONS : "submits"
    BATCHES ||--o{ LEAVE_APPLICATIONS : "belongs to"
    LEAVE_APPLICATIONS ||--o{ LEAVE_APPROVALS : "decision history"

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        enum role
        string full_name
        string phone
        bool is_active
        datetime created_at
    }
    TRAINERS {
        int id PK
        int user_id FK,UK
        string trainer_code UK
        string specialization
        date joining_date
        enum status
    }
    LEARNERS {
        int id PK
        int user_id FK,UK
        string learner_code UK
        date joining_date
        enum status
    }
    BATCHES {
        int id PK
        string batch_code UK
        string batch_name
        string course_name
        date start_date
        date end_date
        enum status
    }
    TRAINER_BATCHES {
        int id PK
        int trainer_id FK
        int batch_id FK
        date assigned_date
        bool is_active
    }
    LEARNER_BATCHES {
        int id PK
        int learner_id FK
        int batch_id FK
        date start_date
        date end_date
        bool is_active
    }
    ATTENDANCE {
        int id PK
        int learner_id FK
        int batch_id FK
        date attendance_date
        enum status
        int leave_application_id FK
        string remarks
        int marked_by FK
        int updated_by FK
    }
    ATTENDANCE_AUDIT_LOGS {
        int id PK
        int attendance_id FK
        int changed_by FK
        string previous_status
        string new_status
        string reason
        datetime changed_at
    }
    LEAVE_APPLICATIONS {
        int id PK
        int learner_id FK
        int batch_id FK
        enum duration_type
        enum half_day_session
        date from_date
        date to_date
        decimal total_days
        text reason
        string document_path
        enum status
        int reviewed_by FK
        text reviewer_remarks
    }
    LEAVE_APPROVALS {
        int id PK
        int leave_application_id FK
        int reviewer_id FK
        enum action
        text remarks
        datetime action_at
    }
    HOLIDAYS {
        int id PK
        date holiday_date UK
        string name
        enum holiday_type
        string description
    }
    NOTIFICATIONS {
        int id PK
        int user_id FK
        string title
        text message
        string category
        bool is_read
        datetime created_at
    }
    SYSTEM_SETTINGS {
        string setting_key PK
        string setting_value
        string description
        int updated_by FK
    }
    PASSWORD_RESET_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime used_at
    }
```
