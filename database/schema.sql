-- Calibo AI Academy - Attendance and Leave Tracking System
-- MySQL 8.0+ Relational Database Schema
-- Charset: utf8mb4, Engine: InnoDB

CREATE DATABASE IF NOT EXISTS `calibo_attendance_new`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `calibo_attendance_new`;

-- 1. Users (Login credentials and role information)
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(64) NOT NULL,
    `email` VARCHAR(160) NOT NULL,
    `password_hash` VARCHAR(255) NOT NULL,
    `role` ENUM('admin', 'trainer', 'learner') NOT NULL,
    `full_name` VARCHAR(150) NOT NULL,
    `phone` VARCHAR(20) NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `session_version` INT NOT NULL DEFAULT 1,
    `last_login_at` DATETIME NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `uq_users_username` UNIQUE (`username`),
    CONSTRAINT `uq_users_email` UNIQUE (`email`),
    INDEX `idx_users_role_active` (`role`, `is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Trainers (Trainer profile details)
CREATE TABLE IF NOT EXISTS `trainers` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `trainer_code` VARCHAR(32) NOT NULL,
    `specialization` VARCHAR(150) NULL,
    `joining_date` DATE NOT NULL,
    `status` ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `uq_trainers_user_id` UNIQUE (`user_id`),
    CONSTRAINT `uq_trainers_code` UNIQUE (`trainer_code`),
    CONSTRAINT `fk_trainers_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX `idx_trainers_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Learners (Learner profile details)
CREATE TABLE IF NOT EXISTS `learners` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `learner_code` VARCHAR(32) NOT NULL,
    `joining_date` DATE NOT NULL,
    `status` ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `uq_learners_user_id` UNIQUE (`user_id`),
    CONSTRAINT `uq_learners_code` UNIQUE (`learner_code`),
    CONSTRAINT `fk_learners_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX `idx_learners_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Batches (Academy batch details)
CREATE TABLE IF NOT EXISTS `batches` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `batch_code` VARCHAR(32) NOT NULL,
    `batch_name` VARCHAR(120) NOT NULL,
    `course_name` VARCHAR(150) NOT NULL,
    `description` VARCHAR(255) NULL,
    `start_date` DATE NOT NULL,
    `end_date` DATE NULL,
    `status` ENUM('active', 'completed', 'inactive') NOT NULL DEFAULT 'active',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `uq_batches_code` UNIQUE (`batch_code`),
    CONSTRAINT `uq_batches_name` UNIQUE (`batch_name`),
    INDEX `idx_batches_status` (`status`),
    INDEX `idx_batches_dates` (`start_date`, `end_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Trainer-Batch Assignments (Supports multiple trainers per batch and multiple batches per trainer)
CREATE TABLE IF NOT EXISTS `trainer_batches` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `trainer_id` INT NOT NULL,
    `batch_id` INT NOT NULL,
    `assigned_date` DATE NOT NULL,
    `unassigned_date` DATE NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `uq_trainer_batch` UNIQUE (`trainer_id`, `batch_id`),
    CONSTRAINT `fk_tb_trainer` FOREIGN KEY (`trainer_id`) REFERENCES `trainers` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_tb_batch` FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX `idx_tb_batch_active` (`batch_id`, `is_active`),
    INDEX `idx_tb_trainer_active` (`trainer_id`, `is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Learner-Batch Assignments & Transfer History
-- Business Rule: A learner can belong to only ONE active batch at a time (enforced via service transaction + app logic).
-- Historical records are preserved with start_date, end_date, and is_active = 0 on transfer.
CREATE TABLE IF NOT EXISTS `learner_batches` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `learner_id` INT NOT NULL,
    `batch_id` INT NOT NULL,
    `start_date` DATE NOT NULL,
    `end_date` DATE NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `transfer_reason` VARCHAR(255) NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_lb_learner` FOREIGN KEY (`learner_id`) REFERENCES `learners` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_lb_batch` FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX `idx_lb_learner_active` (`learner_id`, `is_active`),
    INDEX `idx_lb_batch_dates` (`batch_id`, `start_date`, `end_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Leave Applications
CREATE TABLE IF NOT EXISTS `leave_applications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `learner_id` INT NOT NULL,
    `batch_id` INT NOT NULL,
    `duration_type` ENUM('full_day', 'half_day') NOT NULL DEFAULT 'full_day',
    `half_day_session` ENUM('morning', 'afternoon') NULL,
    `from_date` DATE NOT NULL,
    `to_date` DATE NOT NULL,
    `total_days` DECIMAL(5, 2) NOT NULL DEFAULT 1.00,
    `reason` TEXT NOT NULL,
    `document_original_name` VARCHAR(255) NULL,
    `document_stored_name` VARCHAR(255) NULL,
    `document_mime_type` VARCHAR(100) NULL,
    `status` ENUM('pending', 'approved', 'rejected', 'cancelled') NOT NULL DEFAULT 'pending',
    `submitted_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `reviewed_by` INT NULL,
    `reviewed_at` DATETIME NULL,
    `reviewer_remarks` TEXT NULL,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `fk_leave_learner` FOREIGN KEY (`learner_id`) REFERENCES `learners` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_leave_batch` FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT `fk_leave_reviewer` FOREIGN KEY (`reviewed_by`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX `idx_leave_learner_status` (`learner_id`, `status`),
    INDEX `idx_leave_batch_status` (`batch_id`, `status`),
    INDEX `idx_leave_dates` (`from_date`, `to_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Leave Approvals History
CREATE TABLE IF NOT EXISTS `leave_approvals` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `leave_application_id` INT NOT NULL,
    `reviewer_id` INT NOT NULL,
    `action` ENUM('approved', 'rejected', 'cancelled') NOT NULL,
    `remarks` TEXT NULL,
    `action_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_la_leave` FOREIGN KEY (`leave_application_id`) REFERENCES `leave_applications` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_la_reviewer` FOREIGN KEY (`reviewer_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX `idx_la_leave` (`leave_application_id`),
    INDEX `idx_la_reviewer` (`reviewer_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Attendance Records
CREATE TABLE IF NOT EXISTS `attendance` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `learner_id` INT NOT NULL,
    `batch_id` INT NOT NULL,
    `attendance_date` DATE NOT NULL,
    `status` ENUM('present', 'absent', 'late', 'on_leave') NOT NULL,
    `leave_application_id` INT NULL,
    `is_half_day_leave` TINYINT(1) NOT NULL DEFAULT 0,
    `half_day_other_status` ENUM('present', 'absent') NULL,
    `remarks` VARCHAR(255) NULL,
    `marked_by` INT NOT NULL,
    `updated_by` INT NULL,
    `marked_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `uq_attendance_learner_batch_date` UNIQUE (`learner_id`, `batch_id`, `attendance_date`),
    CONSTRAINT `fk_att_learner` FOREIGN KEY (`learner_id`) REFERENCES `learners` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_att_batch` FOREIGN KEY (`batch_id`) REFERENCES `batches` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT `fk_att_leave` FOREIGN KEY (`leave_application_id`) REFERENCES `leave_applications` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT `fk_att_marked_by` FOREIGN KEY (`marked_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT `fk_att_updated_by` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE,
    INDEX `idx_att_batch_date` (`batch_id`, `attendance_date`),
    INDEX `idx_att_learner_date` (`learner_id`, `attendance_date`),
    INDEX `idx_att_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Attendance Audit Logs
CREATE TABLE IF NOT EXISTS `attendance_audit_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `attendance_id` INT NOT NULL,
    `changed_by` INT NOT NULL,
    `previous_status` VARCHAR(20) NULL,
    `new_status` VARCHAR(20) NOT NULL,
    `previous_remarks` VARCHAR(255) NULL,
    `new_remarks` VARCHAR(255) NULL,
    `reason` VARCHAR(255) NOT NULL,
    `source` VARCHAR(40) NOT NULL DEFAULT 'manual_correction',
    `changed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_audit_attendance` FOREIGN KEY (`attendance_id`) REFERENCES `attendance` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT `fk_audit_user` FOREIGN KEY (`changed_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
    INDEX `idx_audit_attendance` (`attendance_id`),
    INDEX `idx_audit_changed_at` (`changed_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Holidays and Non-Working Days
CREATE TABLE IF NOT EXISTS `holidays` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `holiday_date` DATE NOT NULL,
    `name` VARCHAR(120) NOT NULL,
    `holiday_type` ENUM('national', 'academy', 'non_working') NOT NULL DEFAULT 'academy',
    `description` VARCHAR(255) NULL,
    `created_by` INT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `uq_holidays_date` UNIQUE (`holiday_date`),
    CONSTRAINT `fk_holidays_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Notifications
CREATE TABLE IF NOT EXISTS `notifications` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `title` VARCHAR(150) NOT NULL,
    `message` TEXT NOT NULL,
    `category` VARCHAR(40) NOT NULL DEFAULT 'info',
    `link` VARCHAR(255) NULL,
    `is_read` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `fk_notif_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX `idx_notif_user_read` (`user_id`, `is_read`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. System Settings (Admin-configurable policies per BRD)
CREATE TABLE IF NOT EXISTS `system_settings` (
    `setting_key` VARCHAR(64) PRIMARY KEY,
    `setting_value` VARCHAR(255) NOT NULL,
    `description` VARCHAR(255) NOT NULL,
    `updated_by` INT NULL,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT `fk_settings_user` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Password Reset Tokens
CREATE TABLE IF NOT EXISTS `password_reset_tokens` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `user_id` INT NOT NULL,
    `token_hash` VARCHAR(128) NOT NULL,
    `expires_at` DATETIME NOT NULL,
    `used_at` DATETIME NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT `uq_reset_token_hash` UNIQUE (`token_hash`),
    CONSTRAINT `fk_reset_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
    INDEX `idx_reset_expires` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
