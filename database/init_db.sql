-- Calibo AI Academy - Default Policy Settings Initialization Script
-- NOTE: First execute database/schema.sql in MySQL Workbench or CLI,
-- or run the recommended Python initializer from the project root:
--   python scripts/init_db.py

USE `calibo_attendance`;

-- Default Academy Policy Settings (Idempotent)
INSERT INTO `system_settings` (`setting_key`, `setting_value`, `description`) VALUES
    ('leave_approval_authority', 'both', 'Who can approve/reject leaves: both (Admin & assigned Trainer) or admin_only'),
    ('attendance_correction_days', '7', 'Number of past days a Trainer is allowed to edit attendance records'),
    ('late_counts_as_present', 'true', 'Whether Late attendance status counts as attended in percentage calculation'),
    ('allow_past_date_leave', 'true', 'Whether learners are permitted to apply for leave on past dates'),
    ('max_past_leave_days', '14', 'Maximum days in the past allowed when past-date leave is enabled'),
    ('weekly_off_days', '5,6', 'Comma-separated non-working weekday indexes (0=Mon .. 5=Sat, 6=Sun)'),
    ('academy_name', 'Calibo AI Academy', 'Displayed organization name across portal and exported reports')
ON DUPLICATE KEY UPDATE
    `description` = VALUES(`description`);
