-- Academic Course & Schedule Planner
-- Sample Development Data
-- CSAI 203 - Fall 2026

USE academic_planner;


-- 1. Academic Programs

INSERT INTO AcademicPrograms
    (program_id, program_name, required_credit_hours)
VALUES
    (1, 'Data Science and Artificial Intelligence', 144),
    (2, 'Computer Science', 144);


-- 2. Academic Terms

INSERT INTO AcademicTerms
    (term_id, term_name, start_date, end_date)
VALUES
    (1, 'Fall 2025', '2025-09-21', '2026-01-15'),
    (2, 'Spring 2026', '2026-02-08', '2026-06-15'),
    (3, 'Fall 2026', '2026-09-20', '2027-01-15'),
    (4, 'Spring 2027', '2027-02-07', '2027-06-15');
    -- 3. Courses

INSERT INTO Courses
    (course_id, course_code, course_title,
     description, department, credit_hours)
VALUES
    (1, 'CSAI101', 'Introduction to Programming',
     'Fundamentals of programming and problem solving.',
     'CSAI', 3),

    (2, 'CSAI102', 'Object-Oriented Programming',
     'Classes, objects, inheritance and polymorphism.',
     'CSAI', 3),

    (3, 'CSAI201', 'Data Structures',
     'Lists, stacks, queues, trees and graphs.',
     'CSAI', 3),

    (4, 'CSAI203', 'Introduction to Software Engineering',
     'Software development processes and system design.',
     'CSAI', 3),

    (5, 'CSAI204', 'Database Systems',
     'Relational databases, SQL and database design.',
     'CSAI', 3),

    (6, 'MATH101', 'Calculus I',
     'Limits, derivatives and integration.',
     'MATH', 3),

    (7, 'MATH102', 'Linear Algebra',
     'Matrices, vectors and linear transformations.',
     'MATH', 3),

    (8, 'MATH201', 'Probability and Statistics',
     'Probability distributions and statistical analysis.',
     'MATH', 3),

    (9, 'MATH303', 'Linear and Nonlinear Programming',
     'Mathematical optimization techniques.',
     'MATH', 3),

    (10, 'DSAI301', 'Machine Learning',
     'Supervised and unsupervised learning techniques.',
     'DSAI', 3),

    (11, 'DSAI308', 'Deep Learning',
     'Neural networks and deep learning architectures.',
     'DSAI', 3),

    (12, 'DSAI302', 'Data Visualization',
     'Visual representation and exploration of data.',
     'DSAI', 3);


-- 4. Prerequisites

INSERT INTO Prerequisites
    (course_id, prerequisite_course_id)
VALUES
    (2, 1),
    (3, 2),
    (4, 2),
    (5, 1),
    (8, 6),
    (9, 7),
    (10, 3),
    (10, 7),
    (10, 8),
    (11, 10),
    (12, 1);
    -- 5. Sections

INSERT INTO Sections
    (section_id, course_id, term_id,
     section_number, instructor, capacity)
VALUES
    (1, 4, 3, '01', 'Dr. Mohamed Sami Rakha', 40),
    (2, 4, 3, '02', 'Eng. Aya', 35),
    (3, 5, 3, '01', 'Dr. Ahmed Hassan', 40),
    (4, 5, 3, '02', 'Eng. Omar Khaled', 35),
    (5, 9, 3, '01', 'Dr. Ahmed Sayed AbdelSamea', 45),
    (6, 9, 3, '02', 'Eng. Mariam Ahmed', 40),
    (7, 10, 3, '01', 'Dr. Mohamed Ali', 40),
    (8, 10, 3, '02', 'Eng. Youssef Ibrahim', 35),
    (9, 11, 3, '01', 'Dr. Mostafa Mahmoud', 40),
    (10, 11, 3, '02', 'Eng. Nour Ahmed', 35),
    (11, 12, 3, '01', 'Dr. Sarah Hassan', 30),
    (12, 3, 3, '01', 'Dr. Mahmoud Adel', 40);
    INSERT INTO MeetingTimes
    (section_id, day_of_week, start_time, end_time, location)
VALUES
    (1, 'Sunday', '09:00:00', '10:30:00', 'Room 101'),
    (1, 'Tuesday', '09:00:00', '10:30:00', 'Room 101'),
    (2, 'Monday', '11:00:00', '12:30:00', 'Room 102'),
    (2, 'Wednesday', '11:00:00', '12:30:00', 'Room 102'),
    (3, 'Sunday', '10:00:00', '11:30:00', 'Room 201'),
    (3, 'Tuesday', '10:00:00', '11:30:00', 'Room 201'),
    (4, 'Monday', '09:00:00', '10:30:00', 'Room 202'),
    (4, 'Wednesday', '09:00:00', '10:30:00', 'Room 202'),
    (5, 'Sunday', '12:00:00', '13:30:00', 'Room 301'),
    (5, 'Tuesday', '12:00:00', '13:30:00', 'Room 301'),
    (6, 'Monday', '13:00:00', '14:30:00', 'Room 302'),
    (6, 'Wednesday', '13:00:00', '14:30:00', 'Room 302'),
    (7, 'Sunday', '14:00:00', '15:30:00', 'Lab 101'),
    (7, 'Tuesday', '14:00:00', '15:30:00', 'Lab 101'),
    (8, 'Monday', '11:30:00', '13:00:00', 'Lab 102'),
    (8, 'Wednesday', '11:30:00', '13:00:00', 'Lab 102'),
    (9, 'Monday', '09:00:00', '10:30:00', 'Lab 201'),
    (9, 'Wednesday', '09:00:00', '10:30:00', 'Lab 201'),
    (10, 'Sunday', '11:00:00', '12:30:00', 'Lab 202'),
    (10, 'Tuesday', '11:00:00', '12:30:00', 'Lab 202'),
    (11, 'Thursday', '09:00:00', '12:00:00', 'Lab 301'),
    (12, 'Thursday', '12:30:00', '15:30:00', 'Room 401');
    -- 7. Users

INSERT INTO Users
    (user_id, full_name, email, password_hash, role)
VALUES
    (1, 'Seif', 'seif@example.com',
     'scrypt:32768:8:1$nTZEQSnBBy7jjupi$3c59555f079590ce91281ba8f9f21c02697c2a5164f30dd9983a6c8359ca0dedcf836fa8642b01534b5263457171e9cb8f8531fde8059b53bbad005806843e6a',
     'admin'),

    (2, 'Mohab', 'mohab@example.com',
     'scrypt:32768:8:1$nTZEQSnBBy7jjupi$3c59555f079590ce91281ba8f9f21c02697c2a5164f30dd9983a6c8359ca0dedcf836fa8642b01534b5263457171e9cb8f8531fde8059b53bbad005806843e6a',
     'student'),

    (3, 'Eyad', 'eyad@example.com',
     'scrypt:32768:8:1$nTZEQSnBBy7jjupi$3c59555f079590ce91281ba8f9f21c02697c2a5164f30dd9983a6c8359ca0dedcf836fa8642b01534b5263457171e9cb8f8531fde8059b53bbad005806843e6a',
     'student');


-- 8. Students

INSERT INTO Students
    (student_id, user_id, program_id, student_number)
VALUES
    (1, 2, 1, '20240001'),
    (2, 3, 1, '20240002');


-- 9. Administrators

INSERT INTO Administrators
    (admin_id, user_id)
VALUES
    (1, 1);
    -- 10. Completed Courses

INSERT INTO CompletedCourses
    (student_id, course_id, term_id, grade, earned_credits)
VALUES
    -- Mohab's completed courses
    (1, 1, 1, 'A', 3),
    (1, 6, 1, 'B+', 3),
    (1, 7, 1, 'A-', 3),
    (1, 2, 2, 'A', 3),
    (1, 3, 2, 'B+', 3),
    (1, 8, 2, 'B', 3),

    -- Eyad's completed courses
    (2, 1, 1, 'B+', 3),
    (2, 6, 1, 'A', 3),
    (2, 7, 1, 'B', 3),
    (2, 2, 2, 'B+', 3),
    (2, 8, 2, 'A-', 3);
    -- 11. Semester Plans

INSERT INTO SemesterPlans
    (plan_id, student_id, term_id, plan_name)
VALUES
    (1, 1, 3, 'Fall 2026 - Main Plan'),
    (2, 1, 3, 'Fall 2026 - Alternative Plan'),
    (3, 2, 3, 'Fall 2026 - Main Plan');


-- 12. Planned Sections

INSERT INTO PlannedSections
    (plan_id, section_id)
VALUES
    -- Mohab's main plan
    (1, 1),
    (1, 5),
    (1, 7),

    -- Mohab's alternative plan
    (2, 2),
    (2, 4),
    (2, 6),

    -- Eyad's main plan
    (3, 1),
    (3, 5),
    (3, 11);
    -- 13. Grade Scales

INSERT INTO GradeScales
    (scale_id, scale_name, description, is_active)
VALUES
    (1, 'Standard 4.0 Scale',
     'Sample grading system for GPA and CGPA calculations.',
     TRUE);


-- 14. Grade Scale Entries

INSERT INTO GradeScaleEntries
    (scale_id, letter_grade, grade_points,
     min_percentage, max_percentage)
VALUES
    (1, 'A+', 4.00, 95.00, 100.00),
    (1, 'A',  4.00, 90.00, 94.99),
    (1, 'A-', 3.70, 85.00, 89.99),
    (1, 'B+', 3.30, 80.00, 84.99),
    (1, 'B',  3.00, 75.00, 79.99),
    (1, 'B-', 2.70, 70.00, 74.99),
    (1, 'C+', 2.30, 65.00, 69.99),
    (1, 'C',  2.00, 60.00, 64.99),
    (1, 'C-', 1.70, 55.00, 59.99),
    (1, 'D',  1.00, 50.00, 54.99),
    (1, 'F',  0.00,  0.00, 49.99);

-- Preserve the Phase 4 policy: F counts in GPA but earns no credit.
UPDATE GradeScaleEntries
SET earns_credit = FALSE
WHERE scale_id = 1 AND letter_grade = 'F';

    -- 15. Degree Requirements

INSERT INTO DegreeRequirements
    (requirement_id, program_id, requirement_name,
     required_credit_hours)
VALUES
    -- Data Science and Artificial Intelligence
    (1, 1, 'University Requirements', 18),
    (2, 1, 'Mathematics Requirements', 24),
    (3, 1, 'Computer Science Core', 42),
    (4, 1, 'Artificial Intelligence Core', 42),
    (5, 1, 'Elective Courses', 18),

    -- Computer Science
    (6, 2, 'University Requirements', 18),
    (7, 2, 'Mathematics Requirements', 24),
    (8, 2, 'Computer Science Core', 72),
    (9, 2, 'Elective Courses', 30);


-- 16. Requirement Courses

INSERT INTO RequirementCourses
    (requirement_id, course_id)
VALUES
    -- DSAI Mathematics Requirements
    (2, 6),
    (2, 7),
    (2, 8),
    (2, 9),

    -- DSAI Computer Science Core
    (3, 1),
    (3, 2),
    (3, 3),
    (3, 4),
    (3, 5),

    -- DSAI Artificial Intelligence Core
    (4, 10),
    (4, 11),
    (4, 12),

    -- CS Mathematics Requirements
    (7, 6),
    (7, 7),
    (7, 8),
    (7, 9),

    -- CS Computer Science Core
    (8, 1),
    (8, 2),
    (8, 3),
    (8, 4),
    (8, 5),

    -- CS Elective Courses
    (9, 10),
    (9, 11),
    (9, 12);
    -- =====================================================
-- Additional Sample Data for Schema Refinement
-- =====================================================

-- Set all sample courses as active
UPDATE Courses
SET is_active = TRUE;

-- Set sample section status and available seats
UPDATE Sections
SET
    is_active = TRUE,
    available_seats = FLOOR(capacity * 0.6);

-- Set preferred semester plans
UPDATE SemesterPlans
SET is_preferred = CASE
    WHEN plan_name = 'Fall 2026 - Main Plan' THEN TRUE
    ELSE FALSE
END;

-- Set demonstration prerequisite minimum grades
UPDATE Prerequisites
SET minimum_grade = 'D';

-- FR-15: Treat the sample plans as saved with the current details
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
