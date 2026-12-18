-- Academic Course & Schedule Planner
-- Database Schema
-- CSAI 203 - Fall 2026

CREATE DATABASE IF NOT EXISTS academic_planner
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE academic_planner;


-- 1. Users

CREATE TABLE IF NOT EXISTS Users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'admin') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


-- 2. Academic Programs

CREATE TABLE IF NOT EXISTS AcademicPrograms (
    program_id INT AUTO_INCREMENT PRIMARY KEY,
    program_name VARCHAR(150) NOT NULL UNIQUE,
    required_credit_hours INT NOT NULL,
    CHECK (required_credit_hours > 0)
);


-- 3. Students

CREATE TABLE IF NOT EXISTS Students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    program_id INT NOT NULL,
    student_number VARCHAR(30) NOT NULL UNIQUE,

    FOREIGN KEY (user_id)
        REFERENCES Users(user_id),

    FOREIGN KEY (program_id)
        REFERENCES AcademicPrograms(program_id)
);


-- 4. Administrators

CREATE TABLE IF NOT EXISTS Administrators (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,

    FOREIGN KEY (user_id)
        REFERENCES Users(user_id)
);
-- 5. Courses

CREATE TABLE IF NOT EXISTS Courses (
    course_id INT AUTO_INCREMENT PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    course_title VARCHAR(150) NOT NULL,
    description TEXT,
    department VARCHAR(100) NOT NULL,
    credit_hours INT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CHECK (credit_hours > 0)
);


-- 6. Prerequisites

CREATE TABLE IF NOT EXISTS Prerequisites (
    course_id INT NOT NULL,
    prerequisite_course_id INT NOT NULL,
    minimum_grade VARCHAR(10) DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    PRIMARY KEY (course_id, prerequisite_course_id),

    FOREIGN KEY (course_id) REFERENCES Courses(course_id),
    FOREIGN KEY (prerequisite_course_id) REFERENCES Courses(course_id),

    CHECK (course_id <> prerequisite_course_id),
    CONSTRAINT chk_prerequisite_active CHECK (is_active IN (0, 1))
);


-- 7. Academic Terms

CREATE TABLE IF NOT EXISTS AcademicTerms (
    term_id INT AUTO_INCREMENT PRIMARY KEY,
    term_name VARCHAR(50) NOT NULL UNIQUE,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,

    CHECK (end_date > start_date)
);


-- 8. Sections

CREATE TABLE IF NOT EXISTS Sections (
    section_id INT AUTO_INCREMENT PRIMARY KEY,
    course_id INT NOT NULL,
    term_id INT NOT NULL,
    section_number VARCHAR(20) NOT NULL,
    instructor VARCHAR(100),
    capacity INT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    available_seats INT DEFAULT NULL,
    delivery_mode ENUM('in_person', 'online', 'hybrid') DEFAULT NULL,

    UNIQUE (course_id, term_id, section_number),

    FOREIGN KEY (course_id) REFERENCES Courses(course_id),
    FOREIGN KEY (term_id) REFERENCES AcademicTerms(term_id),

    CONSTRAINT chk_section_capacity_nonnegative CHECK (capacity >= 0),

    CONSTRAINT chk_available_seats
    CHECK (available_seats >= 0 AND available_seats <= capacity)
);


-- 9. Meeting Times

CREATE TABLE IF NOT EXISTS MeetingTimes (
    meeting_id INT AUTO_INCREMENT PRIMARY KEY,
    section_id INT NOT NULL,
    day_of_week ENUM(
        'Sunday',
        'Monday',
        'Tuesday',
        'Wednesday',
        'Thursday',
        'Friday',
        'Saturday'
    ) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    location VARCHAR(100),

    FOREIGN KEY (section_id)
        REFERENCES Sections(section_id),

    CHECK (end_time > start_time)
);
-- 10. Semester Plans

CREATE TABLE IF NOT EXISTS SemesterPlans (
    plan_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    term_id INT NOT NULL,
    plan_name VARCHAR(100) NOT NULL,
    is_preferred BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    UNIQUE (student_id, term_id, plan_name),

    FOREIGN KEY (student_id) REFERENCES Students(student_id),
    FOREIGN KEY (term_id) REFERENCES AcademicTerms(term_id)
);


-- 11. Planned Sections

CREATE TABLE IF NOT EXISTS PlannedSections (
    plan_id INT NOT NULL,
    section_id INT NOT NULL,
    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- FR-15: Section details when the student last saved the plan
    reviewed_at TIMESTAMP NULL DEFAULT NULL,
    reviewed_capacity INT DEFAULT NULL,
    reviewed_available_seats INT DEFAULT NULL,
    reviewed_meetings VARCHAR(1024) DEFAULT NULL,

    PRIMARY KEY (plan_id, section_id),

    FOREIGN KEY (plan_id)
        REFERENCES SemesterPlans(plan_id)
        ON DELETE CASCADE,

    FOREIGN KEY (section_id)
        REFERENCES Sections(section_id)
);


-- 12. Completed Courses

CREATE TABLE IF NOT EXISTS CompletedCourses (
    completed_course_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    course_id INT NOT NULL,
    term_id INT NOT NULL,
    grade VARCHAR(10) NOT NULL,
    earned_credits INT NOT NULL,

    UNIQUE (student_id, course_id, term_id),

    FOREIGN KEY (student_id)
        REFERENCES Students(student_id),

    FOREIGN KEY (course_id)
        REFERENCES Courses(course_id),

    FOREIGN KEY (term_id)
        REFERENCES AcademicTerms(term_id),

    CHECK (earned_credits >= 0)
);
-- 13. Grade Scales

CREATE TABLE IF NOT EXISTS GradeScales (
    scale_id INT AUTO_INCREMENT PRIMARY KEY,
    scale_name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    repeat_policy ENUM(
        'all_attempts', 'latest_attempt', 'best_attempt'
    ) NOT NULL DEFAULT 'all_attempts'
);


-- 14. Grade Scale Entries

CREATE TABLE IF NOT EXISTS GradeScaleEntries (
    entry_id INT AUTO_INCREMENT PRIMARY KEY,
    scale_id INT NOT NULL,
    letter_grade VARCHAR(10) NOT NULL,
    grade_points DECIMAL(4,2) NOT NULL,
    min_percentage DECIMAL(5,2) NOT NULL,
    max_percentage DECIMAL(5,2) NOT NULL,
    include_in_gpa BOOLEAN NOT NULL DEFAULT TRUE,
    earns_credit BOOLEAN NOT NULL DEFAULT TRUE,

    UNIQUE (scale_id, letter_grade),

    FOREIGN KEY (scale_id)
        REFERENCES GradeScales(scale_id),

    CHECK (grade_points >= 0),
    CHECK (min_percentage >= 0),
    CHECK (max_percentage <= 100),
    CHECK (max_percentage >= min_percentage),
    CONSTRAINT chk_grade_include_in_gpa CHECK (include_in_gpa IN (0, 1)),
    CONSTRAINT chk_grade_earns_credit CHECK (earns_credit IN (0, 1))
);


-- 15. Degree Requirements

CREATE TABLE IF NOT EXISTS DegreeRequirements (
    requirement_id INT AUTO_INCREMENT PRIMARY KEY,
    program_id INT NOT NULL,
    requirement_name VARCHAR(150) NOT NULL,
    required_credit_hours INT NOT NULL,

    UNIQUE (program_id, requirement_name),

    FOREIGN KEY (program_id)
        REFERENCES AcademicPrograms(program_id),

    CHECK (required_credit_hours > 0)
);


-- 16. Requirement Courses

CREATE TABLE IF NOT EXISTS RequirementCourses (
    requirement_id INT NOT NULL,
    course_id INT NOT NULL,

    PRIMARY KEY (requirement_id, course_id),

    FOREIGN KEY (requirement_id)
        REFERENCES DegreeRequirements(requirement_id),

    FOREIGN KEY (course_id)
        REFERENCES Courses(course_id)
);

-- 17. Academic rule audit history (FR-20)

CREATE TABLE IF NOT EXISTS AcademicRuleAudit (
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
