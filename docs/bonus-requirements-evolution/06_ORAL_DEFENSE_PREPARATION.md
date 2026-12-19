# 06 — Oral Defense Preparation

## Numbers to remember

| | |
|---|---|
| Functional requirements | 22 original + 5 new = **27** (rubric assumed 20; TA confirmation line in SRS v2.0) |
| New use cases | **UC-39 – UC-43**, in **Figures 4 and 5** of SRS v2.0 |
| New tests | **132** = 82 unit + 50 integration |
| Full regression | **785 passed** (653 + 132) in the preparation environment; re-run on your machine and CI |
| Schema changes | **None** |
| New dependency | `tzdata` (Windows time zones for the calendar) |

## 60-second overview (say this first)

"Phase 5 delivered all 22 requirements. For Bonus Part 2 I added five student requirements: export the academic record as CSV, export a plan to a calendar, compare two plans, estimate a GPA from hypothetical grades, and duplicate a plan. I kept the existing MVC with service and repository layers: each feature is a thin Blueprint route calling one new service, and every service **reuses** existing rules — ownership checks, prerequisite eligibility, section availability, conflict detection and the GPA service — instead of copying them. No database change was needed. The only new write is plan duplication, which runs in one transaction with row locks and rolls back completely on failure. I added 132 unit and integration tests, and the full suite passes. I updated the SRS to v2.0 with use cases, flows and a traceability matrix, and the SDD to v2.0 with class and sequence diagrams and the design decisions."

---

## FR-23 — Academic record CSV export

**Demo:** Completed Courses → Download CSV → open in Excel.

**Code:** `controllers/export_controller.py` `academic_record_csv()` (line 47) → `services/academic_record_export_service.py` `build_csv()` (line 99), `neutralize_formula()` (line 33).

| Question | Answer |
|---|---|
| How do you stop a student downloading someone else's record? | The route takes **no student id**. The id comes from the session through `get_current_student_id()`, and the repository query filters `WHERE cc.student_id = %s`. A test passes `?student_id=1` and still gets only Eyad's rows. |
| What is CSV formula injection? | A cell starting with `=`, `+`, `-` or `@` is executed by Excel as a formula (e.g. `=HYPERLINK(...)` or DDE). We prefix such text with `'` so it is shown as text. Tabs/CR/LF and leading spaces are covered too. Numbers are not changed. |
| Why not just delete the dangerous characters? | That would change the student's data. The apostrophe is the OWASP recommendation: lossless and visible. |
| Why the BOM? | So Excel detects UTF-8 (names in Arabic display correctly). |
| Why can't admins use it? | `@role_required("student")` — admins get 403. It is a student's own record (FR-03). |

## FR-24 — Calendar export (.ics)

**Demo:** open a plan → Export to Calendar → import into Google Calendar → classes repeat weekly until 15 Jan 2027.

**Code:** `export_controller.semester_plan_calendar()` (line 74) → `CalendarExportService.build_calendar()` (line 265); `build_vtimezone()` (line 141); RRULE (line 356).

| Question | Answer |
|---|---|
| Where do the dates come from? | `AcademicTerms.start_date / end_date` of the plan's term. First event = first matching weekday on or after the start; `RRULE:FREQ=WEEKLY;UNTIL=` the end date 23:59:59 in Cairo, converted to UTC as RFC 5545 requires. |
| "Do not invent missing meeting information" — how? | We reuse FR-12's `Section.has_verified_meetings`. Sections with missing/incomplete meetings are **skipped and named** to the student; if nothing is exportable, no file is produced and the student gets a message. |
| Why build a VTIMEZONE? | Egypt has daylight saving: the Fall term starts at UTC+3 and switches to UTC+2 on 30 Oct 2026. The VTIMEZONE is generated from the IANA database, so times stay correct after the switch. A test checks the +0300 → +0200 transition. |
| Why `tzdata`? | Windows Python has no time-zone database; `tzdata` provides it. If a zone is still unavailable we fall back to floating local times (same clock times) rather than guessing an offset. |
| Is the file valid? | CRLF line endings, lines folded at 75 octets (tested with Arabic text), text escaping of `, ; \` and newlines, unique UIDs per meeting. |

## FR-25 — Compare two plans

**Demo:** Semester Plans → Compare Two Plans (Mohab: Main vs Alternative) → badges "Different section", "Only in first/second", seats, conflict status.

**Code:** `semester_plan_controller.compare_plans()` (line 121) → `PlanComparisonService.validate_selection()` (74), `compare()` (174), `compare_sections()` (123).

| Question | Answer |
|---|---|
| How are conflicts calculated? | Not new code: each plan goes through `ScheduleService.analyze()` — the FR-12 rules. |
| What does availability mean? | From current section data: available (seats > 0), full, unconfirmed (seats unknown), inactive. Same rules as `Section.unavailable_reason`. |
| What if I select the same plan twice, or type letters? | Redirect to the plan list with a message (4 integration tests). |
| What if I put another student's plan id in the URL? | 404 — the repository only returns plans `WHERE student_id = <session student>`. |
| Why GET? | It is read-only, so it is safe and bookmarkable; a test proves no table changes. |

## FR-26 — Hypothetical GPA

**Demo:** What-if GPA → choose plan → A, B+, A- → Estimate → 3.46 → 3.54 (+0.08); Completed Courses unchanged.

**Code:** `gpa_calculator_controller.calculator()` (line 28) → `HypotheticalGPAService.calculate()` (126); lines 216–217 call `GPAService.calculate_gpa`.

| Question | Answer |
|---|---|
| Did you write a new GPA formula? | No. We call Mohab's `GPAService.get_grading_scale()` and `calculate_gpa()` with the active scale's points, include-in-GPA flags and **repeat policy** (strategy). So the estimate follows exactly the same rules as FR-16/FR-17. |
| How are grades not saved? | Hypothetical attempts are Python dictionaries in memory (negative ids). No repository write method is ever called; unit tests use a read-only repository that fails on any other call, and an integration test compares `CompletedCourses` before and after. |
| What if I retake a course I failed? | The configured policy decides: under *latest attempt* the hypothetical attempt (later term) replaces the F; under *all attempts* both count. Both are tested. |
| Validation? | Grade must be in the active scale; blank = not counted; grade fields for courses not in the plan are ignored; CSRF on POST; plan must be yours (404). |
| Check the math | Recorded quality points 51.9 over 15 hours = 3.46. Three A's add 36.0 over 9 hours: 87.9 / 24 = 3.6625 → **3.66**. |

## FR-27 — Duplicate plan

**Demo:** plan → Duplicate Plan → name → new plan opens with the same 3 sections; original unchanged. Then set a section's seats to 0 and show the refusal.

**Code:** `semester_plan_controller.duplicate_plan()` (line 154) → `PlanDuplicationService.duplicate()` (102), `validate_sections()` (63) → `SemesterPlanService.validate_section_for_plan()` (626) → `SemesterPlanRepository.duplicate_plan()` (444).

| Question | Answer |
|---|---|
| Why re-validate instead of copying rows? | Seats, activity or eligibility may have changed since the original plan was built. We apply **the same function** used when adding a section (FR-10): active, seats confirmed and > 0, prerequisites through the `PrerequisiteChecker` adapter, conflicts with the other copied sections. |
| What if one section fails? | **All-or-nothing**: nothing is created and every reason is shown. Trade-off: one full section blocks the copy, but a copy never silently drops a course (AD-3 in the SDD). |
| Show me the transaction | `duplicate_plan()`: `SELECT … FOR UPDATE` on the source plan (owner check, line 466) and its sections (485); compare with the validated set (492, rollback if different); `INSERT` plan; `INSERT` sections; record FR-15 baseline; `COMMIT` (523); any exception → `ROLLBACK` (529) and re-raise. |
| How did you test rollback? | (1) Make a statement fail **after** the plan and sections were inserted (foreign-key error on section 999999) → assert no new plan and no new PlannedSections rows. (2) Pass an outdated section list → returns None, nothing written. (3) Simulated `DatabaseError` through HTTP → safe message, nothing written. |
| Two requests with the same name at once? | The UNIQUE (student_id, term_id, plan_name) constraint rejects the second; we catch `IntegrityError` 1062, roll back and show the duplicate-name message. |
| Why is the copy not preferred? | FR-09 allows one preferred plan per term; a copy is a draft, so the original keeps its status (tested). |

---

## Cross-cutting questions

| Question | Answer |
|---|---|
| Why 404 and not 403 for another student's plan? | Consistent with the existing plan routes, and it does not reveal that the plan id exists (AD-10). |
| Where is CSRF? | Global `CSRFProtect`. Every POST form has `csrf_token`; tests show POST without it returns 400 and writes nothing. GET routes are read-only. |
| Why no schema change? | Nothing new needs storing: exports and comparisons are computed on request, hypothetical grades must not be stored, duplication uses existing tables (AD-2). |
| Where do the patterns appear? | **Application Factory** `create_app()` registers the new Blueprints; **Blueprints** `exports`, `gpa_calculator`; **Repository** all SQL in repositories, new `duplicate_plan()`; **Strategy** repeat policy in `GPAService`, reused by FR-26; **Adapter** `PrerequisiteChecker`, reused by FR-27. |
| How did you avoid breaking teammates' work? | Small additive edits to shared files, new files for new code, no existing test changed, full regression passes. |
| Why does the SRS say 27 and not 25? | The original SRS already had 22 (dashboard and graduation progress). We preserved all of them; 22 + 5 = 27, documented in the version history with a TA confirmation line. |
| What is a traceability matrix for? | It links each requirement to use cases, design elements, code files and tests, so we can prove coverage and find the impact of a change (SRS §3.6). |
| What did you not verify? | Manual import into every calendar app, usability with participants, and separate performance measurements. These are stated in the documents. |

## Demo checklist (before the defense)

1. Fresh demo database, server running, logged in as a student with two plans.
2. Excel or Google Sheets ready for the CSV; a test Google Calendar for the `.ics`.
3. SRS v2.0 open at §3.1.1 (highlighted FRs), Figure 4/5, UC-43 table, §3.6 RTM.
4. SDD v2.0 open at Figure 1 (architecture), §3.3 (patterns), Figure 4 (class), Figure 5 (duplicate sequence), §5 (decisions).
5. Terminal ready: `python -m pytest -q` and `python -m pytest -v tests/test_plan_duplication_integration.py -k rollback`.
