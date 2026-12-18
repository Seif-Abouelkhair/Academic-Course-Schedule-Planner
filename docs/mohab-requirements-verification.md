# Phase 5 Requirements Verification — Mohab Mohamed

- **Project:** Academic Course & Schedule Planner
- **Course:** CSAI 203 — Introduction to Software Engineering, Fall 2026
- **Team member:** Mohab Mohamed (repository README); Git commit author: Mohab Hussien
- **Student ID:** 202401064
- **Assigned requirements:** FR-16, FR-17, FR-18, FR-19, FR-20
- **GitHub account reported by the contributor:** `s-mohabhussien-prog`
- **Verification date:** 18 December 2026
- **Status:** Code verification complete at commit `d009265b729ca9ecc4e0f0b7f62b56f32acb0f43`; 644 regression tests passed, database isolation and concurrency tests passed, and both CI checks passed. Documentation-only commit and its CI are the final delivery steps.

## 1. Scope and verification method

The audit compares the original requirements in `docs/SRS.docx` (FR-16–FR-20 and relevant use cases, including UC-36–UC-38), `docs/SDD.pdf`, `docs/Phase_4_Implementation_Report.docx`, the repository README, academic-record, authorization and testing guides, and the actual source and tests. The project's documented architecture is a Flask MVC application using repository and service layers, MySQL 8.4, and HTML/Jinja templates. Python 3.14 and the project's pinned dependencies are retained.

The Phase 4 report recorded 426 passing tests and identified GPA/progress as supporting functionality rather than fully counted requirements. The Phase 5 integrated baseline supplied by the team recorded 518 passing tests. The audited implementation builds on commit `45e474a6656068f1cd0f2850c393da237bf61560` (including Seif's finalization and Eyad's contribution). The contributor's fresh fetch before the correction confirmed that this SHA was the latest remote main and that the original feature branch was 0 commits behind and 3 ahead. The concurrency-fix commit was subsequently added to that same feature branch. Both teammates' existing modules remain intact; integration changes to student academic displays and the existing dashboard use the shared GPA/credit policy.

Verification included source review, navigation and route review, validation and transaction review, inspection of test assertions, execution of database-independent tests, and review of the contributor's terminal and GitHub CI output. No existing tests were removed or weakened.

## 2. Requirement-by-requirement findings

| ID | Requirement | Verified behavior | Verification status |
|---|---|---|---|
| FR-16 | Calculate semester GPA | The selected academic term is validated. Decimal-based credit-weighted GPA excludes unsupported/missing or explicitly excluded grades, lists excluded attempts and reasons, and safely returns no GPA when included credits are zero. The active grading scale and policies are displayed. | Implemented; final corrected code passed full regression and CI. |
| FR-17 | Calculate cumulative GPA and track academic progress | Configured repeat policies (all, latest eligible or best eligible attempt), grade-inclusion flags, earned-credit rules, unique passed courses, remaining credits and unmet/unverified prerequisites are used. Latest attempts are ordered by term dates. Results are recomputed from student records. | Implemented; final corrected code passed full regression and CI. |
| FR-18 | Manage course catalog | Administrator can list, create, edit, deactivate/reactivate and delete unreferenced courses. Required fields, positive integer credits, duplicate codes and references are checked. Historical credit hours cannot be modified while academic records reference a course. | Implemented; test coverage includes validation, referential protection, RBAC and CSRF. The concurrent credit-hour edit edge case was corrected and the real-MySQL lock test passed. |
| FR-19 | Manage offerings, sections and capacity | Administrator creates and updates course-term sections, identifier, instructor, multiple meeting times, location/delivery mode, active status, capacity and stored available seats. Non-negative integer and availability constraints are checked. Capacity cannot fall below previously reported unavailable seats. Saved-plan references prevent section reassignment. | Implemented; final corrected code passed full regression and CI. |
| FR-20 | Manage prerequisites, grading rules and administrative reports | Create, update, deactivate/reactivate prerequisites; reject self-dependencies and direct/indirect cycles; validate minimum grade and grade scale entries. Grade scales can be created, edited and activated, with audit history of academic rule changes. Course/section capacity and planning demand reports support term filters, distinct plan counts and empty states. | Implemented; final corrected code passed full regression and CI. |

## 3. Implementation traceability

All paths are relative to the repository root.

| Requirement | Implementation files |
|---|---|
| FR-16 | `src/app/services/gpa_service.py`; `src/app/services/academic_record_service.py`; `src/app/repositories/completed_course_repository.py`; `src/app/controllers/academic_progress_controller.py`; `src/app/templates/student/completed_courses.html`; `src/app/models/completed_course.py` (existing). |
| FR-17 | FR-16 files; `src/app/services/progress_service.py`; `src/app/services/prerequisite_summary_service.py`; `src/app/services/prerequisite_service.py`; `src/app/repositories/degree_requirement_repository.py` (existing); `src/app/services/dashboard_service.py` (policy integration). |
| FR-18 | `src/app/models/course.py`; `src/app/repositories/course_repository.py`; `src/app/services/admin_course_service.py`; `src/app/controllers/admin_controller.py`; `src/app/templates/admin/courses.html`; `src/app/templates/admin/course_form.html`; `src/app/templates/admin/dashboard.html`. |
| FR-19 | `src/app/models/section_offering.py`; `src/app/models/meeting_time.py` (existing); `src/app/repositories/section_repository.py`; `src/app/services/admin_section_service.py`; `src/app/controllers/admin_controller.py`; `src/app/templates/admin/sections.html`; `src/app/templates/admin/section_form.html`; `src/app/templates/student/course_details.html`. |
| FR-20 | `src/app/repositories/prerequisite_repository.py`; `src/app/repositories/grading_rule_repository.py`; `src/app/repositories/audit_repository.py`; `src/app/repositories/admin_report_repository.py`; `src/app/services/admin_prerequisite_service.py`; `src/app/services/grading_rule_service.py`; `src/app/services/academic_rule_errors.py`; `src/app/services/admin_report_service.py`; `src/app/controllers/admin_controller.py`; `src/app/templates/admin/prerequisites.html`; `src/app/templates/admin/grading_rules.html`; `src/app/templates/admin/grading_form.html`; `src/app/templates/admin/academic_rule_audit.html`; `src/app/templates/admin/reports.html`. |

Shared implementation: `database/schema.sql`, `database/seed.sql`, `database/migrations/003_academic_admin.sql`, `src/app/__init__.py`, `src/app/repositories/base_repository.py`. Existing `src/app/utils/auth_decorators.py` provides role and identity enforcement.

### Database and architecture review

- `CompletedCourses`, `Courses`, `Students`, `AcademicTerms`, `GradeScales`, `GradeScaleEntries`, `AcademicPrograms`, `DegreeRequirements` and `RequirementCourses` support GPA and progress.
- `Sections` and `MeetingTimes` represent course-term offerings; `SemesterPlans` and `PlannedSections` provide saved planning-demand data. The schema does not represent actual enrollment transactions.
- `Prerequisites` supports logical deactivation; `AcademicRuleAudit` records responsible administrator, timestamp, operation, entity key and before/after JSON.
- Repositories issue parameterized SQL; services validate and calculate; controllers coordinate requests and render templates; models represent course and section data. No SQL is embedded in templates.
- Mutating administrative routes use POST with Flask-WTF CSRF protection and `@role_required("admin")`. Student academic routes derive student identity from the authenticated session. Academic record retrieval, update and deletion include the student's ID in repository conditions.
- Database constraints protect unique codes, attempts, course-term section identities, foreign keys, valid capacities and grading flags. Administrative transactions roll back failed mutations and failed audit writes.
- Migration 003 is required once for existing databases already at migration 002; fresh databases use the updated schema and seed. Back up an existing database before migration. MySQL DDL implicitly commits, so migration 003 is not an atomic rollbackable operation.

## 4. Tests mapped to requirements

| Requirement | Existing and added unit/repository tests | MySQL/HTTP integration tests |
|---|---|---|
| FR-16 | `tests/test_gpa_service.py`; `tests/test_configurable_academic_policies.py`; `tests/test_completed_course_repository.py`; `tests/test_academic_record_service.py` | `tests/test_academic_policy_integration.py`; `tests/test_completed_course_integration.py` |
| FR-17 | `tests/test_progress_service.py`; `tests/test_configurable_academic_policies.py`; `tests/test_academic_record_service.py`; `tests/test_dashboard_service.py`; `tests/test_graduation_service.py` | `tests/test_academic_policy_integration.py`; `tests/test_completed_course_integration.py`; `tests/test_phase5_integration.py` |
| FR-18 | `tests/test_admin_course_service.py`; `tests/test_course_catalog.py` (mixed unit/integration); `tests/test_completed_course_repository.py` | `tests/test_admin_course_integration.py`; `tests/test_academic_policy_integration.py` (credit-lock regression) |
| FR-19 | `tests/test_admin_section_service.py`; `tests/test_semester_plan_service.py`; `tests/test_schedule_service.py` | `tests/test_admin_section_integration.py`; `tests/test_academic_admin_schema.py`; `tests/test_semester_plan_integration.py` |
| FR-20 | `tests/test_admin_academic_rules.py`; `tests/test_admin_report_service.py`; `tests/test_configurable_academic_policies.py`; `tests/test_course_catalog.py` (prerequisite eligibility cases) | `tests/test_admin_rules_integration.py`; `tests/test_admin_report_integration.py`; `tests/test_academic_admin_schema.py`; `tests/test_academic_policy_integration.py` |

Security/regression coverage includes `tests/test_rbac.py`, `tests/test_rbac_integration.py`, and integrated semester planning, login and registration suites.

## 5. Missing functionality discovered and corrections made

| Finding | Correction |
|---|---|
| Phase 4 contained GPA and progress helpers but lacked explicit selected-term reporting, configurable repeat/inclusion policies and unmet prerequisite summary. | Reused existing GPA, progress and prerequisite services; added the configured rules, detailed exclusions, term selection and program-linked summary. |
| No administrator course CRUD with deletion safeguards. | Added validated course administration and reference checks, including protection of historical credits. |
| No administrator offering/section and capacity management. | Added validated course-term section administration, schedule/location/delivery settings, capacity controls and student catalog integration. |
| No administrator prerequisite/grading configuration and audit/report workflow. | Added prerequisite cycle checks, grading rule configuration, transactional audit history and two read-only report categories. |
| Final audit identified a race between record validation and an administrator changing course credit hours before the record is saved. | Commit `d009265b729ca9ecc4e0f0b7f62b56f32acb0f43` shared-locks the grading policy first and then the course row, retaining the lock through record creation/update commit. It adds three unit/repository regression cases and one real-MySQL two-connection NOWAIT lock test. All four tests passed within the 644-test regression suite. No schema change is needed. |
| Earlier terminal verification showed the Stage 5 patch was initially omitted (623 tests instead of 640). | Applied the missing patch and reran the canonical test directory; the contributor subsequently reported 640 passed. |

## 6. Test results and evidence

| Run | Passed | Failed | Skipped | Evidence/status |
|---|---:|---:|---:|---|
| Phase 4 historical baseline | 426 | 0 | Not separately reported | Phase 4 implementation report |
| Integrated Phase 5 baseline | 518 | 0 | Not separately reported | Contributor's original test output |
| Original assigned contribution — Windows `python -m pytest .\tests -q` | 640 | 0 | 0 reported | Contributor's terminal output: 83.00 s |
| Original contribution GitHub CI | 2 checks | 0 checks | 0 checks | Contributor's `gh pr checks --watch` output: both successful, no pending checks |
| Final audit — database-independent tests | 434 | 0 | 0 | Directly executed in isolated Python 3.14 environment: 425 passed plus 9 prerequisite unit cases (15 unrelated cases deselected from mixed module) |
| Final audit — full test collection | — | — | — | 644 test cases collected after the four additional regression cases |
| Isolated assistant environment — MySQL connectivity probe | 0 | 1 environment failure | 0 | Local server unavailable; real MySQL verification subsequently succeeded on the contributor's Windows project and GitHub CI. This infrastructure failure is not a regression result. |
| Corrected code — database isolation and academic-policy integration | 6 | 0 | 0 | Contributor ran `python -m pytest .\tests\test_database.py .\tests\test_academic_policy_integration.py -q`: 6 passed in 1.65 s. |
| Corrected code — complete project regression | 644 | 0 | 0 | Contributor ran `python -m pytest .\tests -q`: 644 passed in 81.52 s. All tests in the canonical test directory executed. |
| Corrected code — GitHub Actions | 2 checks | 0 checks | 0 checks | Contributor's `gh pr checks 11 --watch` output: all checks successful, no pending/cancelled/skipped checks; durations 1m45s and 2m3s. |

The first delivered contribution added 122 tests (100 database-independent and 22 MySQL/integration cases). The correction adds another four (three database-independent and one MySQL integration case), totaling 126 additional tests relative to the audited 518-test baseline. All 644 tests passed on the contributor's Windows project. The canonical `tests` directory was explicitly selected to avoid collecting a backup nested project. The CI workflow also executes the full `python -m pytest -q` suite and Docker build against a fresh MySQL 8.4 database.

## 7. Deployment and usage verification

- Existing database at migration 002: back up and apply `database/migrations/003_academic_admin.sql` once to the correct database. A fresh database initialized with `database/schema.sql` and `database/seed.sql` already contains these changes.
- Start the app with `python -m flask --app src.app:create_app run` using the configured development environment.
- Student: open Completed Courses, choose an academic term, inspect semester GPA, cumulative GPA, grading policy, earned/remaining credits and unmet prerequisite list.
- Administrator: open Administrator Dashboard; verify Manage Courses, Manage Sections, Manage Prerequisites, Grading Rules, Academic Rule History and Administrative Reports. Generate both report categories and filter by term. Verify that students are denied administrator URLs.
- Do not commit virtual environments, local database credentials, temporary patches or unrelated nested repositories.

## 8. Known limitations and verification boundaries

- GPA and academic progress are estimates based on self-reported history and configured grading policies. They are not official university academic records or verified university regulations.
- Availability is administrator-maintained data, not live enrollment. Unknown seats remain unknown. Planning reports count saved plans and distinct students, not registrations.
- Prerequisite summary covers active program-linked courses that have not already been passed; unavailable or incomplete academic information is reported as requiring confirmation.
- No new term-management subsystem or enrollment service is introduced; offerings are course-term sections under existing architecture. Existing authentication, semester planning and graduation features remain owned by the relevant team members.
- The known academic-record/course-credit concurrency race has been corrected. The regression verifies that another connection cannot acquire an exclusive lock on the course while the record-validation transaction holds a shared lock. Full concurrent load/stress testing, all possible transaction interleavings, and a comprehensive security penetration test are outside the demonstrated test coverage.
- The isolated assistant environment inspected the integrated snapshot and ran database-independent tests, but remote Git fetch failed certificate verification and its local MySQL service could not start. The contributor's Git, Windows MySQL regression and GitHub CLI output established the integrated baseline, correction commit, 644 passing tests, database isolation and successful CI. Evidence is attributed to the contributor's output rather than inferred from test collection.

## 9. GitHub contribution and final delivery

| Item | Value |
|---|---|
| Repository | https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner |
| Contribution branch | https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/tree/feature/mohab-academic-admin |
| Pull request | https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/pull/11 |
| Original CI status | 2 successful, 0 failing, 0 pending (terminal evidence) |
| Audited integration baseline | `45e474a6656068f1cd0f2850c393da237bf61560` |
| Last verified remote main SHA before correction | `45e474a6656068f1cd0f2850c393da237bf61560` (fresh fetch, 0 behind; contributor's terminal) |
| Submitted contribution branch | `feature/mohab-academic-admin` (same existing branch; no work committed directly to main) |
| Original implementation commit SHA and author | `c2a514c945afcf5c24968c59cdd432871de7f7d1` — Mohab Hussien <s-mohab.hussien@zewailcity.edu.eg> |
| Final verified code commit SHA | `d009265b729ca9ecc4e0f0b7f62b56f32acb0f43` — Prevent concurrent course credit changes during academic record saves |
| Documentation | `docs/mohab-requirements-verification.md`. The report identifies the verified code commit, not its own subsequent documentation commit (a file cannot contain its own commit SHA). The final documentation HEAD and final PR CI should be supplied separately after pushing. |
| Pull request CI (corrected code) | PR #11: 2 successful, 0 failing, 0 pending checks; contributor's terminal output. Do not merge without Seif's review. |

Additional contributor commits (full SHAs, terminal verification):

- `63da1afffff968bde270b01f60ee8f68318e3e5b` — Implement FR-19 section and capacity management.
- `5f257c352acc2733fe8b2dbdb493adcefedc7937` — Add academic administration schema and migration.

The original three commits display Mohab Hussien as author; the README lists the team member as Mohab Mohamed. This documented name variation should be checked against the university's records before the TA's evaluation; no commit-history rewriting was performed.

## 10. Conclusion

The assigned functional scope of FR-16 through FR-20 is implemented and verified against the SRS. The outstanding course-credit concurrency issue has been fixed in the feature branch and verified by the additional regression tests. The contributor's latest complete regression result is **644 passed, 0 failed, 0 skipped**, with database isolation and academic-policy integration tests passing and both GitHub Actions checks successful for the corrected code. No unresolved SRS feature gap was identified within the assigned scope; the stated academic-policy, enrollment-data and exhaustive-concurrency-testing limitations remain. The documentation commit and its CI confirmation complete the delivery; team review and any merge must be performed or authorized by Seif.
