# UI Wireframes & Screen Inventory

The visual design follows the Calibo AI Academy reference dashboard: deep navy-indigo gradient sidebar, light lavender-gray canvas (`#f3f5fc`), crisp white rounded cards, electric purple active states (`#5741ec`), teal donut rings (`#0ea5a0`), pastel status pills, and split-screen branded login.

## 1. Login Screen (`/login`)
```
+----------------------------+-------------------------------+
|  [Calibo AI Academy Logo]  |        Welcome Back           |
|  Attendance & Leave        |  Sign in to your account      |
|  Tracking System           |  [ Email / Username       ]   |
|  [Admin Panel Card]        |  [ Password           (o) ]   |
|  [Trainer Panel Card]      |  [x] Remember  Forgot pwd?    |
|  [Learner Panel Card]      |  [        Sign In         ]   |
|                            |  [Admin] [Trainer] [Learner]  |
+----------------------------+-------------------------------+
```

## 2. Admin Dashboard (`/admin`)
```
+----------+-------------------------------------------------------------+
| Calibo   | Admin Dashboard                      [Bell] [A Admin v]     |
| AI Acad  +-------------------------------------------------------------+
| > Dash   | [Learners][Trainers][Batches][Present][Absent][Leave][Pend] |
|   Batches+--------------------------------+----------------------------+
|   Train. | Academy Attendance Trend       | Pending Leave Requests     |
|   Learn. | [SVG Area Chart]   (92.4% Ring)| Ritesh [Approve] [Reject]  |
|   Assign |                                | Sneha  [Approve] [Reject]  |
|   Attend.+--------------------------------+----------------------------+
|   Leaves | Batches Overview Table         | Quick Actions (5 tiles)    |
|   Report | DIET Path-1 | GenAI | 93% |Act | Create | Trainer | Learner |
|   Holid. |                                | Mark   | Reports           |
|   Settg. +--------------------------------+----------------------------+
+----------+
```

## 3. Trainer Dashboard (`/trainer`)
- 4 KPI cards (Assigned Batches, Total Learners, Avg Attendance, Pending Leaves)
- Left: My Batches list with `Mark ->` shortcuts
- Right: Today's Attendance Donut + breakdown + `Mark Attendance` CTA
- Sub-screens: Assigned Batches (+ Learner roster modal), Mark Attendance (bulk Present, locked On Leave, History tab), Leave Requests (review + remarks + doc), Batch Reports (CSV/Excel export), My Profile.

## 4. Learner Dashboard (`/learner`)
- 5 KPI cards (Attendance %, Present Days, Late Days, Absent Days, Approved Leaves)
- Left: Interactive Monthly Attendance Calendar (Green=Present, Red=Absent, Yellow=Late, Blue=Approved Leave, Grey=Holiday/Off, Purple dot=Pending Leave)
- Right: Quick Actions stack (`Apply for Leave`, `View My Leaves`, `Download Report`) + Recent Attendance list
- Sub-screens: My Attendance (large calendar + table), Apply for Leave (Full/Half day + optional file upload), My Leaves (history, detail modal, cancel pending), Personal Reports (CSV/Excel export), My Profile.
