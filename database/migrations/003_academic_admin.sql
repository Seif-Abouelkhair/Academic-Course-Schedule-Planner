-- Migration 003: Academic administration foundations (FR-16 to FR-20).
-- Run once against an existing database already at migration 002.
-- Select the intended database explicitly on the mysql command line.
-- Do NOT run against a fresh database created from the updated schema.sql.
-- Back up the database before running: MySQL DDL commits implicitly.

-- The old capacity check was unnamed; find its generated name on both
-- Windows and Linux MySQL installations before replacing it.
SET @old_capacity_check = (
    SELECT tc.CONSTRAINT_NAME
    FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS AS tc
    JOIN INFORMATION_SCHEMA.CHECK_CONSTRAINTS AS cc
        ON cc.CONSTRAINT_SCHEMA = tc.CONSTRAINT_SCHEMA
        AND cc.CONSTRAINT_NAME = tc.CONSTRAINT_NAME
    WHERE tc.TABLE_SCHEMA = DATABASE()
        AND LOWER(tc.TABLE_NAME) = 'sections'
        AND tc.CONSTRAINT_TYPE = 'CHECK'
        AND REPLACE(REPLACE(REPLACE(REPLACE(
            LOWER(cc.CHECK_CLAUSE), '`', ''), '(', ''), ')', ''), ' ', '')
            = 'capacity>0'
);

-- If the old constraint is absent, this migration is not applicable.
-- PREPARE fails on NULL instead of applying further changes.
SET @capacity_sql = CONCAT(
    'ALTER TABLE Sections DROP CHECK `',
    REPLACE(@old_capacity_check, '`', '``'),
    '`, ADD CONSTRAINT chk_section_capacity_nonnegative CHECK (capacity >= 0)'
);
PREPARE migration_stmt FROM @capacity_sql;
EXECUTE migration_stmt;
DEALLOCATE PREPARE migration_stmt;

ALTER TABLE Sections
    ADD COLUMN delivery_mode ENUM('in_person', 'online', 'hybrid') DEFAULT NULL;

ALTER TABLE Prerequisites
    ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE,
    ADD CONSTRAINT chk_prerequisite_active CHECK (is_active IN (0, 1));

ALTER TABLE GradeScales
    ADD COLUMN repeat_policy ENUM(
        'all_attempts', 'latest_attempt', 'best_attempt'
    ) NOT NULL DEFAULT 'all_attempts';

ALTER TABLE GradeScaleEntries
    ADD COLUMN include_in_gpa BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN earns_credit BOOLEAN NOT NULL DEFAULT TRUE,
    ADD CONSTRAINT chk_grade_include_in_gpa CHECK (include_in_gpa IN (0, 1)),
    ADD CONSTRAINT chk_grade_earns_credit CHECK (earns_credit IN (0, 1));

-- Existing GPA includes all configured grades and attempts. Existing
-- academic record validation awards zero earned credits specifically for F.
UPDATE GradeScaleEntries
SET earns_credit = FALSE
WHERE UPPER(TRIM(letter_grade)) = 'F';

CREATE TABLE AcademicRuleAudit (
    audit_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    admin_id INT NOT NULL,
    changed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    entity_type VARCHAR(40) NOT NULL,
    entity_key VARCHAR(100) NOT NULL,
    operation ENUM('create', 'update', 'activate', 'deactivate', 'delete') NOT NULL,
    before_data JSON DEFAULT NULL,
    after_data JSON DEFAULT NULL,

    FOREIGN KEY (admin_id) REFERENCES Administrators(admin_id),
    INDEX idx_academic_audit_entity (entity_type, entity_key, changed_at)
);
