# FR-08 — Maintain Completed Courses

## 1. Overview

- **Project:** Academic Course & Schedule Planner
- **Course:** CSAI 203 — Introduction to Software Engineering
- **Development phase:** Phase 4
- **Functional requirement:** FR-08 — Maintain Completed Courses
- **Developer:** Seif Abouelkhair
- **Branch:** `feature/seif-authentication`
- **Status:** Implemented and tested

The completed courses module allows authenticated students to maintain their self-reported academic records and view updated academic performance and credit progress estimates.

## 2. Implemented Functionality

The module supports:

- Viewing completed courses and academic grades.
- Adding completed course records.
- Editing existing academic records.
- Deleting academic records with confirmation.
- Selecting courses and academic terms from the database.
- Validating grades against the active grading scale.
- Preventing duplicate attempts for the same course and academic term.
- Recording repeated course attempts in different academic terms.
- Automatically calculating earned credits.
- Recalculating semester GPA and cumulative GPA.
- Displaying earned credits, remaining credits and estimated academic progress.
- Restricting students to their own academic records.

## 3. Software Architecture

The implementation follows the monolithic Model-View-Controller architecture specified in the Software Design Document.

### 3.1 Model

`src/app/models/completed_course.py`

The CompletedCourse model represents an academic course attempt.

Its attributes include:

- completed_course_id
- student_id
- course_id
- term_id
- grade
- earned_credits

The model supports conversion between Python objects and dictionaries.

### 3.2 Repository Layer

`src/app/repositories/completed_course_repository.py`

The repository manages database operations associated with academic records, courses, academic terms, grading scales and academic program requirements.

All database queries are parameterized. Insert, update and delete operations use transaction management, including commit and rollback.

Record retrieval, modification and deletion are restricted by student ownership.

### 3.3 Factory Pattern

`src/app/repositories/repository_factory.py`

The RepositoryFactory provides a centralized method for creating CompletedCourseRepository instances.

This separates repository creation from business logic and supports dependency mocking during unit testing.

### 3.4 Service Layer

**AcademicRecordService**

`src/app/services/academic_record_service.py`

Responsibilities:

- Academic record validation.
- Duplicate attempt detection.
- Grade validation.
- Academic record creation, modification and deletion.
- Academic summary aggregation.
- Handling database integrity errors.

**GPAService**

`src/app/services/gpa_service.py`

Responsibilities:

- Retrieving the active grading scale.
- Calculating credit-weighted GPA.
- Calculating semester GPA.
- Calculating cumulative GPA.
- Handling missing or unsupported grades.
- Including repeated graded attempts according to the current implementation policy.

**ProgressService**

`src/app/services/progress_service.py`

Responsibilities:

- Calculating earned credit hours.
- Counting passed and failed course attempts.
- Identifying repeated course attempts.
- Calculating remaining credit hours.
- Calculating estimated academic progress.

### 3.5 Controller

`src/app/controllers/academic_progress_controller.py`

The AcademicProgressController handles HTTP requests, validates access permissions, coordinates service operations and renders the corresponding views.

The controller does not execute SQL queries directly.

### 3.6 Views

The following templates implement the user interface:

- `src/app/templates/student/completed_courses.html`
- `src/app/templates/student/completed_course_form.html`
- `src/app/templates/student/dashboard.html`

The stylesheet is located at:

`src/app/static/css/academic_records.css`

## 4. Application Routes

| HTTP Method | Route | Purpose |
|---|---|---|
| GET | /student/completed-courses | View academic records and summary |
| GET | /student/completed-courses/add | Display the add record form |
| POST | /student/completed-courses/add | Create an academic record |
| GET | /student/completed-courses/<id>/edit | Display the edit record form |
| POST | /student/completed-courses/<id>/edit | Update an academic record |
| POST | /student/completed-courses/<id>/delete | Delete an academic record |

All routes require an authenticated student account.

## 5. Database Integration

The implementation uses the existing database schema.

Relevant tables:

- CompletedCourses
- Students
- Courses
- AcademicTerms
- GradeScales
- GradeScaleEntries
- AcademicPrograms

The CompletedCourses table contains a unique constraint on the combination of student_id, course_id and term_id.

This constraint provides database-level protection against duplicate course attempts.

No additional database schema modifications were required for FR-08.

## 6. Business Rules

### 6.1 Academic Record Validation

An academic record must reference an existing course and academic term.

The selected grade must exist in the active grading scale.

The application requires exactly one active grading scale with valid grade entries.

### 6.2 Duplicate Course Attempts

A student cannot create multiple records for the same course in the same academic term.

A course may be attempted again in a different academic term.

### 6.3 Earned Credits

Under the current demonstration grading policy:

- A passed course earns its configured credit hours.
- A course with grade F earns zero credits.
- Repeated passed courses contribute earned credits only once.
- Earned credits are calculated by the application rather than accepted from submitted form data.

### 6.4 GPA Calculation

GPA is calculated using the credit-weighted formula:

GPA = Sum of (Grade Points × Course Credit Hours) / Sum of Attempted Credit Hours

The current implementation includes all valid graded attempts, including repeated attempts and failed courses.

GPA results are rounded to two decimal places.

When no valid graded credit hours are available, GPA is displayed as unavailable.

### 6.5 Academic Progress

Remaining Credits = Maximum of (Required Credits − Earned Credits, 0)

Academic Progress (%) = (Earned Credits / Required Credits) × 100

Academic progress is restricted to the range of 0% to 100%.

These calculations represent credit-based estimates rather than official graduation eligibility.

## 7. Security

The completed courses module incorporates:

- Role-based access control.
- Student authentication.
- Server-side student identity resolution.
- Record-level ownership validation.
- Parameterized SQL queries.
- CSRF protection for state-changing requests.
- POST-only deletion.
- Server-side input validation.
- Database transaction management.
- Protection against manipulated student identifiers.
- Protection against manipulated earned credit values.
- Non-cacheable academic record responses.

Unauthorized access to another student's academic record returns HTTP 404.

Administrators attempting to access student-only academic record routes receive HTTP 403.

Unauthenticated users are redirected to the login page.

## 8. Demonstration Data

The original demonstration dataset contains the following academic summaries:

| Student | Completed Courses | CGPA | Earned Credits | Remaining Credits | Estimated Progress |
|---|---:|---:|---:|---:|---:|
| Mohab | 6 | 3.55 | 18 | 126 | 12.50% |
| Eyad | 5 | 3.46 | 15 | 129 | 10.42% |

Both students belong to an academic program requiring 144 credit hours.

## 9. Testing Results

The implementation was verified using manual testing, automated unit testing and automated integration testing.

| Test Component | Passed Tests |
|---|---:|
| CompletedCourse model | 7 |
| CompletedCourseRepository | 29 |
| GPAService | 19 |
| ProgressService | 25 |
| AcademicRecordService | 42 |
| FR-08 integration tests | 49 |
| Previous regression tests | 98 |
| Total | 269 |

All 269 automated tests passed.

The FR-08 implementation contributed 171 new automated tests.

Both the development and testing databases were restored to their original baseline of 11 academic records after testing.

## 10. Current Limitations and Implementation Decisions

- Academic records are self-reported by students.
- Official university transcript integration is not implemented.
- Administrator-managed academic record modification is not included in the current implementation.
- The grading scale is demonstration data and does not represent a verified official university grading policy.
- The repeated-course GPA policy currently includes all graded attempts.
- Earned credits are counted once per passed course.
- Students can select existing historical courses and academic terms.
- Academic progress is based on credit hours rather than complete degree requirement satisfaction.
- GPA and academic progress calculations support FR-08 but do not constitute complete implementation of FR-16, FR-17 or FR-22.

These implementation decisions must be reviewed against the applicable academic policies before production deployment.

## 11. Requirement Traceability

| FR-08 Capability | Implementation | Verification |
|---|---|---|
| View completed courses and grades | Controller, repository and completed courses view | Manual and integration tests |
| Maintain academic records | AcademicRecordService and record forms | Unit and integration tests |
| Prevent duplicate attempts | Service validation and database unique constraint | Unit and integration tests |
| Validate configured grades | GPAService and AcademicRecordService | Unit and integration tests |
| Update academic performance estimates | GPAService | Unit and integration tests |
| Update credit progress estimates | ProgressService | Unit and integration tests |
| Protect student academic records | Authorization decorators and ownership-restricted queries | Security and integration tests |

## 12. Conclusion

FR-08 has been implemented within the existing MVC architecture using Flask, MySQL, Jinja2, the Repository pattern and the Factory pattern.

The module provides a tested foundation for prerequisite eligibility, semester planning and future academic progress features.