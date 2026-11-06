-- =============================================================================
-- Schema for Subject 06: Synchronous (REST API) vs Asynchronous (RabbitMQ)
-- Two independent databases with least-privilege per-service DB users
-- =============================================================================

CREATE DATABASE IF NOT EXISTS academic_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS finance_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Academic Database (System A)
-- -----------------------------------------------------------------------------
USE academic_db;

CREATE TABLE IF NOT EXISTS students (
    student_id VARCHAR(20) NOT NULL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS courses (
    course_id VARCHAR(20) NOT NULL PRIMARY KEY,
    course_name VARCHAR(160) NOT NULL,
    credits INT NOT NULL,
    tuition_fee DECIMAL(12, 2) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS send_log (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    message_id CHAR(36) NOT NULL,
    scenario VARCHAR(32) NOT NULL DEFAULT 'MANUAL',
    mode ENUM('SYNC', 'ASYNC') NOT NULL,
    sent_at DATETIME(6) NOT NULL,
    acked_at DATETIME(6) NULL,
    academic_ack_ms DOUBLE NULL,
    send_status ENUM(
        'HTTP_OK',
        'HTTP_ERROR',
        'CONN_REFUSED',
        'TIMEOUT',
        'PUBLISHED_CONFIRMED',
        'PUBLISH_FAILED'
    ) NOT NULL,
    http_status INT NULL,
    note TEXT NULL,
    INDEX idx_send_log_message_id (message_id),
    INDEX idx_send_log_scenario_mode (scenario, mode)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- Finance Database (System B)
-- -----------------------------------------------------------------------------
USE finance_db;

CREATE TABLE IF NOT EXISTS fees (
    fee_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    message_id CHAR(36) NOT NULL,
    student_id VARCHAR(20) NOT NULL,
    course_id VARCHAR(20) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    created_at DATETIME(6) NOT NULL,
    processed_mode ENUM('SYNC', 'ASYNC') NOT NULL,
    scenario VARCHAR(32) NOT NULL DEFAULT 'MANUAL',
    CONSTRAINT chk_fees_amount_positive CHECK (amount > 0),
    UNIQUE KEY uq_fees_message_id (message_id),
    INDEX idx_fees_scenario (scenario)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS integration_log (
    log_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    message_id CHAR(36) NULL,
    scenario VARCHAR(32) NOT NULL DEFAULT 'MANUAL',
    mode ENUM('SYNC', 'ASYNC') NOT NULL,
    sent_at DATETIME(6) NULL,
    received_at DATETIME(6) NOT NULL,
    processed_at DATETIME(6) NULL,
    redelivered TINYINT(1) NOT NULL DEFAULT 0,
    status ENUM(
        'SUCCESS',
        'FAILED',
        'DUPLICATE_SKIPPED',
        'REDELIVERED',
        'INVALID_PAYLOAD'
    ) NOT NULL,
    note TEXT NULL,
    INDEX idx_ilog_message_id (message_id),
    INDEX idx_ilog_scenario_mode (scenario, mode)
) ENGINE=InnoDB;

-- -----------------------------------------------------------------------------
-- Least-privilege MySQL accounts (Academic cannot access finance_db & vice versa)
-- -----------------------------------------------------------------------------
CREATE USER IF NOT EXISTS 'academic_user'@'%' IDENTIFIED BY 'academic_pass';
GRANT ALL PRIVILEGES ON academic_db.* TO 'academic_user'@'%';

CREATE USER IF NOT EXISTS 'finance_user'@'%' IDENTIFIED BY 'finance_pass';
GRANT ALL PRIVILEGES ON finance_db.* TO 'finance_user'@'%';

FLUSH PRIVILEGES;
