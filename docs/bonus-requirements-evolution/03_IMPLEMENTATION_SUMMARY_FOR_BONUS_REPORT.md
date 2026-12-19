# 03 — Implementation Summary (for the Bonus Report)

**Course:** CSAI 203 — Introduction to Software Engineering, Fall 2026
**Bonus:** Part 2 — Requirements Evolution & Change Management
**Team:** 13 · **Representative ID:** 202401936
**Author of this part:** Eyad Mohamed (202402463)
**Branch:** `bonus/requirements-evolution` → Pull Request to `main`

## 1. Scope change

Version 1.0 of the SRS specified **22** functional requirements (FR-01–FR-22). The bonus rubric assumes 20; all 22 were preserved and **five** were added (**FR-23–FR-27**), giving **27** functional requirements, recorded in SRS v2.0 with a TA-confirmation line. No existing requirement was removed, renumbered or changed in meaning, and no existing test was removed or weakened.

| New requirement | What the student can do |
|---|---|
| FR-23 Academic Record CSV Export | Download their own completed-course record (code, title, term, term start, credit hours, earned credits, grade) as CSV |
| FR-24 Calendar Export | Export a plan's weekly timetable as an `.ics` file for Google / Outlook / Apple Calendar |
| FR-25 Semester Plan Comparison | Compare two of their plans: sections, credit hours, conflicts, differences, seat availability |
| FR-26 Hypothetical GPA Calculator | Enter possible grades for planned courses and see current vs projected CGPA and term GPA |
| FR-27 Duplicate Semester Plan | Copy one of their plans into a new draft after every section is re-validated |

## 2. How each requirement was implemented

All five follow the existing MVC + Service + Repository architecture: controllers only handle HTTP, services hold the rules, SQL stays in repositories.

### FR-23 — CSV export
- **Route:** `GET /student/exports/academic-record.csv` (`export_bp.academic_record_csv`, new `controllers/export_controller.py`).
- **Service:** `AcademicRecordExportService` reads `CompletedCourseRepository.find_by_student_id` (existing query), sorts by term, writes RFC 4180 CSV with a UTF-8 BOM for Excel.
- **Ownership:** the student id comes only from the session (`get_current_student_id()`); a `student_id` in the URL is ignored.
- **Formula injection:** `neutralize_formula()` prefixes `'` to any text cell starting (after spaces) with `=`, `+`, `-`, `@`, tab, CR or LF.
- **Response:** `text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="academic_record_<student_number>.csv"`, `nosniff`, `no-store`.

### FR-24 — Calendar export
- **Route:** `GET /student/exports/semester-plans/<plan_id>/calendar.ics`.
- **Service:** `CalendarExportService` loads the owned plan, the **actual term start/end dates** and the planned sections with meeting times through `ScheduleService.build_sections`.
- Each verified meeting → one `VEVENT` starting on the first matching weekday on/after the term start, `RRULE:FREQ=WEEKLY;UNTIL=<term end 23:59:59>`, with summary, location and instructor.
- **No invented data:** sections whose meetings are missing/incomplete (`has_verified_meetings == False`) are skipped and named; if nothing can be exported the student is redirected with a message instead of receiving an empty file.
- **Time zone:** a `VTIMEZONE` is generated from the IANA database (`zoneinfo` + `tzdata`), so Egypt's DST change on 30 Oct 2026 is correct; configurable with `CALENDAR_TIMEZONE`.
- RFC 5545 details: CRLF lines, folding at 75 octets (UTF-8 safe), text escaping, stable UIDs.

### FR-25 — Plan comparison
- **Route:** `GET /student/semester-plans/compare?first=<id>&second=<id>` (`semester_plan_bp.compare_plans`).
- **Service:** `PlanComparisonService` validates the selection (two different positive ids), loads both plans **owned by the student** (else 404), and for each plan computes sections, total credits, `ScheduleService.analyze` conflicts and per-section availability (available / full / unconfirmed / inactive). `compare_sections` classifies each course as same section, different section, only in first, only in second; the credit difference is reported.
- Read-only (GET); invalid input redirects to the plan list with a message.

### FR-26 — Hypothetical GPA
- **Route:** `GET, POST /student/gpa-calculator` (new `gpa_calculator_bp`). POST is CSRF-protected.
- **Service:** `HypotheticalGPAService` reuses **`GPAService.get_grading_scale()`** and **`GPAService.calculate_gpa()`** with the active scale's grade points, include-in-GPA flags and repeat-course policy. Hypothetical attempts are built **in memory** (negative ids, the plan's term dates) and combined with the recorded courses to produce current CGPA, projected CGPA, projected term GPA and the change.
- Only grades in the active scale are accepted; blank courses are not counted; grade fields for courses outside the plan are ignored; courses already recorded in that term are not offered.
- **Nothing is saved:** no repository write method is called (unit tests use a read-only repository that fails on any other call; integration tests compare `CompletedCourses` before/after).

### FR-27 — Plan duplication
- **Route:** `GET, POST /student/semester-plans/<plan_id>/duplicate` (form with suggested name "Copy of …"; POST CSRF-protected).
- **Service:** `PlanDuplicationService` validates the name (required, ≤ 100 chars, unique for the student and term), ownership and that the term is still open, then re-validates **every section with fresh data** through the new public `SemesterPlanService.validate_section_for_plan()` — the same FR-10 rules: active section/course, confirmed seats > 0, prerequisite eligibility via the `PrerequisiteChecker` adapter, no conflicts with the other copied sections. **All-or-nothing:** any failure creates nothing and lists the reasons.
- **Repository:** `SemesterPlanRepository.duplicate_plan()` runs **one transaction**: `SELECT … FOR UPDATE` on the source plan (owner check) and its planned sections, verifies they still equal the validated set, inserts the new non-preferred plan and its sections, records the FR-15 review baseline, commits; any exception → `ROLLBACK`. The original plan is never modified.
- Errors: duplicate-name race (`IntegrityError` 1062) → name message; other DB errors → safe message; changed source → retry message.

## 3. Files

| Layer | Added | Modified |
|---|---|---|
| Controllers | `export_controller.py`, `gpa_calculator_controller.py` | `semester_plan_controller.py` (compare, duplicate) |
| Services | `academic_record_export_service.py`, `calendar_export_service.py`, `plan_comparison_service.py`, `hypothetical_gpa_service.py`, `plan_duplication_service.py` | `semester_plan_service.py` (`validate_section_for_plan`) |
| Repositories | — | `semester_plan_repository.py` (`duplicate_plan`) |
| Templates / CSS | `semester_plan_compare.html`, `semester_plan_duplicate.html`, `gpa_calculator.html`, `planning_tools.css` | `completed_courses.html`, `semester_plans.html`, `semester_plan_details.html` |
| App factory | — | `__init__.py` (register 2 Blueprints, `CALENDAR_TIMEZONE`) |
| Dependencies | — | `requirements.txt` (`tzdata==2025.2`) |
| Database | — | **none** (no migration) |

## 4. Testing

| FR | Unit tests | Integration tests (Flask test client + MySQL) |
|---|---|---|
| FR-23 | 21 | 7 |
| FR-24 | 16 | 7 |
| FR-25 | 13 | 10 |
| FR-26 | 16 | 10 |
| FR-27 | 16 | 16 |
| **Total** | **82** | **50** |

Covered: successful operations, invalid inputs, unauthenticated (302) and administrator (403) access, cross-student ownership (404), missing CSRF token (400), database rollback (failed insert inside the transaction, changed source, foreign plan), simulated database failure, and correctness of calculations and exports (e.g. CGPA 3.46 → 3.66 = 87.9 / 24; Fall 2026 events start 2026-09-20 and end 2027-01-15 23:59:59 Cairo).

**Complete regression (`python -m pytest -q`): 785 passed, 0 failed (653 existing + 132 new).** Recorded in the preparation environment (Python 3.13.18, MySQL 8.0.46); the team must re-run with Python 3.14 / MySQL 8.4 and confirm GitHub Actions on the PR before reporting the final numbers. Evidence: `docs/evidence/bonus-pytest-results.txt`.

## 5. Documentation

- **SRS v2.0** (`docs/v2/CSAI203_SRS_v2_Team13_202401936.pdf`, 83 pages): all original FR/NFR/UC content; version history and scope change; FR-23–FR-27 highlighted with acceptance criteria; Figures 4 and 5 (UML use case diagrams); UC-39–UC-43 in IEEE-style tables with preconditions, postconditions, normal, alternative and exception flows; requirements traceability matrices (new FRs in detail, FR-01–FR-27 forward trace, NFR impact); updated interfaces and glossary.
- **SDD v2.0** (`docs/v2/CSAI203_Design_v2_Team13_202401936.pdf`, 34 pages): updated MVC architecture; Application Factory, Blueprints, Repository, Strategy and Adapter patterns; updated detailed class diagram; five new sequence diagrams; component relationships; UI screenshots; data-access, security and error-handling design; 11 architectural decisions with trade-offs; verification.

## 6. Limitations (stated honestly)

- Import into each calendar application and usability with participants were not tested; the `.ics` format is checked by tests against RFC 5545 rules.
- Performance of the new endpoints was not separately measured (they read one student's data).
- Seif's architecture-pattern branch was not part of the Phase 5 archive; pattern names in the SDD must be reconciled after his merge.
- Branch link, commit SHA, PR link and CI result are produced when the steps in `02_POWERSHELL_STEP_BY_STEP.md` are executed with your GitHub account.
