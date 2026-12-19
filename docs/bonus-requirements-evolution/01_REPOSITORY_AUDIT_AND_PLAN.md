# 01 — Repository Audit and Implementation Plan

CSAI 203 Bonus Part 2 — Requirements Evolution & Change Management
Prepared for: Eyad Mohamed (202402463) · Team 13 · Representative 202401936

This is the audit that came before any code was written, and the plan that was then followed.

## 1. What was audited

| Item | Finding |
|---|---|
| Source of truth | `Team13202401936_ Phase5.zip` (Phase 5 delivery tree). It holds no `.git` history, so Seif's newer architecture commits on `main` were **not** in it. |
| Stack | Python / Flask 3.1.3 / Flask-WTF CSRF / MySQL (mysql-connector-python 26.10.0) / Jinja2. Pinned in `requirements.txt`. |
| Architecture | `create_app()` Application Factory; 6 Blueprints (`home`, `auth`, `course`, `academic_progress`, `semester_plans`, `admin`); service layer in `src/app/services`; SQL only in `src/app/repositories` (`BaseRepository`, `RepositoryFactory`); domain models in `src/app/models`. |
| Patterns already present | Application Factory, Blueprints, Repository + Factory, Adapter (`PrerequisiteChecker` → `PrerequisiteService`), Strategy-style repeat-course policy in `GPAService` (`all_attempts`, `latest_attempt`, `best_attempt`). |
| Security baseline | `@role_required` / `login_required` (FR-03), global `CSRFProtect`, ownership by `student_id` in every plan query (foreign plan → 404), `Cache-Control: no-store`, MySQL 503 handler (NFR-08). |
| Requirements | SRS v1.0 (`docs/SRS.docx`) defines **FR-01–FR-22**, **NFR-01–NFR-08**, **UC-01–UC-38**. Its Section 1.5 still says "FR-01 to FR-20 and NFR-01 to NFR-05" (an inconsistency fixed in v2.0). |
| Design | SDD v1.0 exists only as `docs/SDD.pdf` (19 pages): architecture, class diagram, 6 sequence diagrams, 5 wireframes, ERD. |
| Tests | 42 test files. Baseline run on real MySQL from `schema.sql` + `seed.sql`: **653 passed, 0 failed (58.69 s)** — matches the README claim. |
| CI | `.github/workflows/ci.yml` runs on push to `main` and `feature/**`, and on **pull requests to `main`** (so a `bonus/**` branch is tested through its PR). |
| Existing features that must not be duplicated | GPA calculation (FR-16/17), plan CRUD and section add/replace (FR-09–FR-11), conflict detection (FR-12), timetable (FR-13), plan review (FR-15). The five new features **reuse** these, they do not re-implement them. |

## 2. Design decisions taken from the audit

1. **No schema change.** Nothing new must be stored; FR-27 writes only existing tables.
2. **Reuse, don't copy.** FR-27 validates sections through `SemesterPlanService` (same rules as FR-10); FR-26 calls `GPAService.calculate_gpa` with the active scale and policy; FR-24/25 use `ScheduleService`.
3. **Two new Blueprints** (`exports`, `gpa_calculator`) so teammates' controllers change as little as possible; compare/duplicate live in `semester_plans` because they are plan actions.
4. **One service file per requirement**, one unit-test file and one integration-test file per requirement.
5. **Duplicate = all-or-nothing in one transaction** with row locks and an expected-section check.

## 3. Plan (as executed)

| Stage | Work | Verification checkpoint |
|---|---|---|
| 0 | Fetch `main`, create `bonus/requirements-evolution`, coordinate with Seif | `git log` shows latest `main`; Seif confirms his pattern branch status |
| 1 | Repository change: `SemesterPlanRepository.duplicate_plan()` | Rollback tests |
| 2 | Services: 5 new files + `validate_section_for_plan()` | 82 unit tests |
| 3 | Controllers, templates, CSS, factory registration | 50 integration tests |
| 4 | Full regression | `python -m pytest -q` → 785 passed |
| 5 | SRS v2.0 and SDD v2.0 | Documents checked against code and tests |
| 6 | Commit, push, PR, CI, merge with Seif | Branch link, SHA, PR link, green CI |

## 4. Risks and how they were handled

| Risk | Mitigation |
|---|---|
| Seif's architecture refactor touches `src/app/__init__.py` | Our change there is 2 imports + 2 `register_blueprint` calls + 1 config line; re-apply them in his structure if the patch conflicts (guide §3.3). |
| Test date dependency (Fall 2026 ends 2027-01-15) | Duplication tests pin `SemesterPlanService._today` to 2026-12-05, like the existing plan tests. |
| Shared test database pollution | Every new integration file snapshots and restores plans, sections, records and courses. |
| Windows has no IANA time-zone data | `tzdata==2025.2` added; floating-time fallback if a zone is still unavailable. |
| Requirement count mismatch with rubric (20 vs 22) | SRS v2.0 version history explains 22 + 5 = 27 with a TA confirmation line. |
