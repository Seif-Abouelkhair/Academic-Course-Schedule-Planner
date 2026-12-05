# Semester Planner Implementation Guide

## Academic Course & Schedule Planner — CSAI 203 Phase 4

Author: Eyad Ahmed — branch `feature/eyad-semester-planner`

## 1. Implemented Requirements

| Requirement | Status |
|---|---|
| FR-09 Create Semester Plan | Implemented |
| FR-10 Add Course Section to Plan | Implemented (prerequisite check depends on Mohab's FR-07 service, see §8) |
| FR-11 Remove or Replace a Planned Section | Implemented |
| FR-12 Detect Schedule Conflicts | Implemented (reusable `ScheduleService`) |

A simple weekly timetable view is provided to display FR-12 results. It is not
claimed as a complete FR-13 implementation.

## 2. MVC Architecture

| Layer | Files |
|---|---|
| Models | `models/semester_plan.py`, `models/section.py`, `models/meeting_time.py` |
| Repositories | `repositories/semester_plan_repository.py`, `repositories/section_repository.py` (created through `RepositoryFactory`) |
| Services | `services/semester_plan_service.py`, `services/schedule_service.py` |
| Controller | `controllers/semester_plan_controller.py` (blueprint `semester_plans`) |
| Views | `templates/student/semester_plans.html`, `semester_plan_form.html`, `semester_plan_details.html`, `weekly_timetable.html` |
| Styles | `static/css/semester_planner.css` |

Controllers contain no SQL. All queries are parameterized and live in repositories.

### Routes (all require the student role)

| Method | URL | Purpose |
|---|---|---|
| GET | `/student/semester-plans` | List own plans (FR-09) |
| GET/POST | `/student/semester-plans/new` | Create plan (FR-09) |
| GET | `/student/semester-plans/<plan_id>` | Plan details, credits, conflicts, available sections |
| GET | `/student/semester-plans/<plan_id>/timetable` | Weekly timetable (FR-12) |
| POST | `/student/semester-plans/<plan_id>/preferred` | Mark preferred plan (FR-09) |
| POST | `/student/semester-plans/<plan_id>/sections/add` | Add section (FR-10) |
| POST | `/student/semester-plans/<plan_id>/sections/<section_id>/remove` | Remove section (FR-11) |
| POST | `/student/semester-plans/<plan_id>/sections/<section_id>/replace` | Replace section (FR-11) |

## 3. Database Integration

The existing schema is used without changes: `SemesterPlans`, `PlannedSections`,
`Sections`, `MeetingTimes`, `Courses`, `AcademicTerms`.

Transactions with rollback on failure:

- Plan creation (clearing the previous preferred plan + insert).
- Setting the preferred plan.
- Adding / removing a section (plus updating `updated_at`).
- Replacing a section: delete and insert run in one transaction. If either
  step fails, the transaction is rolled back and the original section remains.

## 4. Business Rules

FR-09
- Plans can only be created for terms whose end date has not passed.
- Plan name is required (max 100 characters) and must be unique per student and
  term (case-insensitive; also enforced by the database `UNIQUE` constraint).
- Several plans may exist for the same term. Only one is preferred per term.

FR-10 — a section is rejected (with the reason shown) when it:
- does not exist, or belongs to a different term than the plan;
- is inactive, or its course is inactive;
- is already in the plan, or another section of the same course is already in the plan;
- has `available_seats = 0`;
- fails the prerequisite check (`ineligible`) or eligibility cannot be confirmed
  (`requires_confirmation`, SRS FR-07 — never treated as eligible);
- overlaps another planned section (SDD Figure 4).

If seat information is missing (`available_seats IS NULL`), selection is blocked until availability can be confirmed. Planning is not official registration.

FR-11
- Removal and replacement require confirmation in the browser.
- The replacement must be another section of the same course and passes the same
  validation as FR-10 (availability, seats, prerequisites, meeting-time conflicts
  against the other planned sections).
- Total credit hours and the timetable are recalculated from the database on
  every page load; confirmation messages show the new total.

FR-12 (`ScheduleService`)
- Overlap rule: `start_a < end_b AND start_b < end_a` on the same day.
- Adjacent classes (one ends when the next starts) do not conflict.
- Every meeting of every section is compared (multiple meetings per section).
- Each conflict reports both courses/sections, the day and the overlapping interval.
- Sections with no meetings or incomplete meetings are marked **unverified**; a
  plan is only reported as conflict-free when all meeting times are verified.
- Public methods: `build_sections`, `meetings_overlap`, `find_conflicts`,
  `find_conflicts_with`, `get_unverified_sections`, `analyze`,
  `build_weekly_timetable`.

## 5. Security and Ownership

- Every route uses `@role_required("student")`; guests are redirected to login,
  administrators receive 403.
- The student identity comes only from `get_current_student_id()`; any
  `student_id` submitted by the browser is ignored.
- Every plan query, insert, update and delete includes `student_id` in its
  `WHERE` clause. Requests for another student's plan return 404.
- All state changes use POST with CSRF tokens.

## 6. Prerequisite Integration (Mohab — FR-07)

Agreed interface:

```python
PrerequisiteService().check_eligibility(student_id, course_id) -> {
    "status": "eligible" | "ineligible" | "unverified",
    "eligible": bool,
    "satisfied": [...],
    "unsatisfied": [...],
    "unverified": [...],
    "message": str
}
```

`SemesterPlanService` loads `services/prerequisite_service.py` through a small
adapter (`PrerequisiteChecker`). Until that module exists, or if it raises an
error or returns an unexpected result, eligibility is treated as
`requires_confirmation` and the section is **not** added. Validation is never
bypassed.

## 7. Test Results

| Test File | Type | Tests |
|---|---|---:|
| test_schedule_service.py | Unit | 18 |
| test_semester_plan_service.py | Unit (mocked repositories) | 55 |
| test_semester_plan_repository.py | Unit (mocked database) | 16 |
| test_semester_plan_integration.py | Integration (academic_planner_test) | 44 |
| **New tests** | | **133** |

Integrated regression results pending. Main baseline: 293 passing tests before semester planner integration. Two adapter regression tests were added.

Integration tests replace the prerequisite service with a controlled fake so
FR-10/FR-11 rules can be tested before FR-07 is merged. They snapshot and
restore all planning data, so the test database returns to its seed state.

<!-- Update with your own local run (date, Python version, duration) before the PR. -->

## 8. Current Limitations

- Prerequisite enforcement relies on Mohab's `PrerequisiteService`; until it is
  merged, adding sections through the UI is blocked with an "eligibility could not
  be confirmed" message. The combined behaviour must be re-tested after his merge.
- Conflicts block new additions and replacements; conflicts that already exist in
  saved data are highlighted but not removed automatically.
- Alternative section suggestions (FR-14), plan save/reopen review flags (FR-15)
  and a full FR-13 timetable are outside this scope.
- Plan rename and plan deletion are not implemented.
- Seat availability is not reserved; it reflects the latest stored data only.

## 9. Requirement Traceability

| Requirement / Use Case | Implementation | Tests |
|---|---|---|
| FR-09 / UC-09, UC-12 | `SemesterPlanService.create_plan`, `set_preferred_plan`, `get_plans` | service: create/duplicate/preferred; integration: create, multiple plans, duplicates, preferred, ownership |
| FR-10 / UC-10 | `SemesterPlanService.add_section`, `_validate_candidate`, `PrerequisiteChecker` | service: rejection matrix, prerequisites, conflicts; integration: term, inactive, full, prerequisites, conflict |
| FR-11 / UC-11 | `remove_section`, `replace_section`, `SemesterPlanRepository.replace_section` | service + repository rollback; integration: remove, replace, conflicting replacement, FK rollback |
| FR-12 / UC-15 | `ScheduleService` | schedule service unit tests; integration: conflict display, unverified section |

## Final Integration and Testing Results

### Automated Testing

Command: python -m pytest -q

- Previous automated tests: 293
- New semester planner tests: 133
- Total tests: 426
- Passed: 426
- Failed: 0
- Execution time: 27.00 seconds
- Success rate: 100%

### Manual Integration Testing

All eight manual scenarios passed:

1. Dashboard displays all three academic planning features.
2. Semester planner opens successfully.
3. A new semester plan can be created.
4. An eligible course section can be added.
5. Conflicting course sections are rejected.
6. A planned section can be replaced.
7. Weekly timetable and planned credit hours update correctly.
8. Removing a section updates the total credit hours.

### Integration Corrections

- Preserved existing authentication and academic records features.
- Preserved the course catalog and prerequisite eligibility service.
- Registered the semester planner controller and repositories.
- Integrated prerequisite eligibility validation.
- Prevented selection when seat availability is unknown.
- Updated automated tests to reflect the integrated behavior.

### Contribution Attribution

The original semester planner implementation was provided by Eyad.
Seif performed integration, compatibility corrections, regression
testing, manual verification, and GitHub integration.

### Implementation Coverage

- FR-09: Create Semester Plan
- FR-10: Add Course Section to Plan
- FR-11: Remove or Replace a Planned Section
- FR-12: Detect Schedule Conflicts

The combined Phase 4 implementation covers 12 of the 22
functional requirements (54.55%).

Academic planning results remain unofficial estimates.

