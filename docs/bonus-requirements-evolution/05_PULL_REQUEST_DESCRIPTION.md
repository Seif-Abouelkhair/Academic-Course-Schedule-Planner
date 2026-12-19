## Bonus Part 2 — Requirements Evolution & Change Management

Adds five functional requirements (FR-23 to FR-27) defined in **SRS v2.0**, with their design in **SDD v2.0**. The 22 original requirements are unchanged; the project now has 27 functional requirements (TA confirmation of the count is pending).

### Features

| FR | Feature | Route |
|---|---|---|
| FR-23 | Academic record CSV export (session-based ownership, CSV formula-injection protection) | `GET /student/exports/academic-record.csv` |
| FR-24 | Semester timetable export to iCalendar (.ics) using stored meeting times and actual term dates; unverified meetings are never exported | `GET /student/exports/semester-plans/<plan_id>/calendar.ics` |
| FR-25 | Side-by-side comparison of two own plans: sections, credits, conflicts, differences, availability | `GET /student/semester-plans/compare` |
| FR-26 | Hypothetical GPA using the existing `GPAService` and configured grading policies; nothing is stored | `GET, POST /student/gpa-calculator` |
| FR-27 | Duplicate an own plan into a new draft; name, ownership, eligibility, availability and conflicts validated; single transaction with rollback | `GET, POST /student/semester-plans/<plan_id>/duplicate` |

### Design

- MVC + Service + Repository, as in the rest of the project. New Blueprints `exports` and `gpa_calculator`, registered in `create_app()`; compare/duplicate added to `semester_plans`.
- Business rules are reused, not copied: `SemesterPlanService.validate_section_for_plan()` (FR-10/FR-12 rules via the `PrerequisiteChecker` adapter), `ScheduleService`, `GPAService` (repeat-policy strategy).
- Only new SQL: `SemesterPlanRepository.duplicate_plan()` — `SELECT … FOR UPDATE`, expected-section check, inserts, FR-15 baseline, commit / rollback.
- **No database schema change.** New dependency: `tzdata==2025.2` (IANA time zones on Windows).

### Tests

- 132 new tests: 82 unit + 50 Flask test-client integration (success, invalid input, 302/403, cross-student 404, CSRF 400, rollback, calculation and export correctness).
- Full regression: `python -m pytest -q` → **___ passed, 0 failed** *(fill in from your run; preparation environment: 785 passed)*.
- No existing test was removed or modified.

### Documents

- `docs/v2/CSAI203_SRS_v2_Team13_202401936.pdf` (+ .docx)
- `docs/v2/CSAI203_Design_v2_Team13_202401936.pdf` (+ .docx)
- `docs/v2/diagrams/`, `docs/v2/screenshots/`, `docs/bonus-requirements-evolution/`, `docs/evidence/bonus-pytest-results.txt`

### Review requests

- @Seif-Abouelkhair — architecture patterns section (SDD §3.3) and blueprint registration; please merge **without deleting** the branch.
- Mohab — FR-26 reuse of `GPAService` and grading policies.
