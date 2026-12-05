-- =====================================================
-- Migration 001: Schema Refinement
-- Academic Course & Schedule Planner
-- =====================================================

-- Run only once on the original demonstration database.
-- Do not run after installing the updated schema.sql.

USE academic_planner;

-- Course active status
ALTER TABLE Courses
ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE;

-- Section active status and available seats
ALTER TABLE Sections
ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE,
ADD COLUMN available_seats INT DEFAULT NULL,
ADD CONSTRAINT chk_available_seats
CHECK (available_seats >= 0 AND available_seats <= capacity);

-- Preferred semester plan status
ALTER TABLE SemesterPlans
ADD COLUMN is_preferred BOOLEAN NOT NULL DEFAULT FALSE;

-- Prerequisite minimum grade
ALTER TABLE Prerequisites
ADD COLUMN minimum_grade VARCHAR(10) DEFAULT NULL;

-- =====================================================
-- Update existing demonstration data
-- =====================================================

START TRANSACTION;

UPDATE Courses
SET is_active = TRUE;

UPDATE Sections
SET
    is_active = TRUE,
    available_seats = FLOOR(capacity * 0.6);

UPDATE SemesterPlans
SET is_preferred = CASE
    WHEN plan_name = 'Fall 2026 - Main Plan' THEN TRUE
    ELSE FALSE
END;

UPDATE Prerequisites
SET minimum_grade = 'D';

COMMIT;