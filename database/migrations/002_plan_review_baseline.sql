-- =====================================================
-- Migration 002: Plan Review Baseline (FR-15)
-- Academic Course & Schedule Planner
-- =====================================================

-- Remembers the section details a student last saved, so the
-- system can report later changes when the plan is reopened.

-- Run only once, as a MySQL administrator, on a database that was
-- created before this migration existed.
-- Do not run after installing the updated schema.sql.

USE academic_planner;

ALTER TABLE PlannedSections
ADD COLUMN reviewed_at TIMESTAMP NULL DEFAULT NULL,
ADD COLUMN reviewed_capacity INT DEFAULT NULL,
ADD COLUMN reviewed_available_seats INT DEFAULT NULL,
ADD COLUMN reviewed_meetings VARCHAR(1024) DEFAULT NULL;

-- Use the current details as the starting point for existing plans.

UPDATE PlannedSections AS ps
INNER JOIN Sections AS s
    ON ps.section_id = s.section_id
SET
    ps.reviewed_at = CURRENT_TIMESTAMP,
    ps.reviewed_capacity = s.capacity,
    ps.reviewed_available_seats = s.available_seats,
    ps.reviewed_meetings = (
        SELECT COALESCE(
            GROUP_CONCAT(
                CONCAT(
                    m.day_of_week, ' ',
                    TIME_FORMAT(m.start_time, '%H:%i'), '-',
                    TIME_FORMAT(m.end_time, '%H:%i'),
                    IF(
                        COALESCE(m.location, '') = '',
                        '',
                        CONCAT(' (', m.location, ')')
                    )
                )
                ORDER BY
                    m.day_of_week + 0,
                    m.start_time,
                    m.end_time,
                    m.location
                SEPARATOR '; '
            ),
            ''
        )
        FROM MeetingTimes AS m
        WHERE m.section_id = s.section_id
    );
