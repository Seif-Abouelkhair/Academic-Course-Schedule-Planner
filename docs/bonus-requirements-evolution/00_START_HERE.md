# CSAI 203 — Bonus Part 2: Requirements Evolution & Change Management

Team 13 · Representative 202401936 · Prepared for Eyad Mohamed (202402463)

Everything requested in the bonus prompt is in this package. Code, tests and documents follow the project's own structure, one file per task.

## Contents

```
CSAI203_Bonus_Part2_Requirements_Evolution/
├── 00_START_HERE.md                                  ← this file
├── CSAI203_SRS_v2_Team13_202401936.pdf               ← deliverable 5 (also in docs/v2/)
├── CSAI203_Design_v2_Team13_202401936.pdf            ← deliverable 6 (also in docs/v2/)
├── bonus-requirements-evolution.patch                ← all changes, apply with git
├── CHANGED_FILES.txt                                 ← files added or modified
└── Academic-Course-Schedule-Planner/                 ← full project with the changes applied
    ├── src/app/controllers/export_controller.py          FR-23, FR-24
    ├── src/app/controllers/gpa_calculator_controller.py  FR-26
    ├── src/app/controllers/semester_plan_controller.py   + FR-25 compare, FR-27 duplicate
    ├── src/app/services/academic_record_export_service.py FR-23
    ├── src/app/services/calendar_export_service.py       FR-24
    ├── src/app/services/plan_comparison_service.py       FR-25
    ├── src/app/services/hypothetical_gpa_service.py      FR-26
    ├── src/app/services/plan_duplication_service.py      FR-27
    ├── src/app/repositories/semester_plan_repository.py  + duplicate_plan() transaction
    ├── src/app/templates/student/…                       3 new pages, 3 updated pages
    ├── tests/test_*_service.py / test_*_integration.py   10 new test files (132 tests)
    ├── docs/v2/                                          SRS v2.0, SDD v2.0 (.pdf + .docx), diagrams, screenshots
    ├── docs/evidence/bonus-pytest-results.txt            recorded test output
    └── docs/bonus-requirements-evolution/
        ├── 01_REPOSITORY_AUDIT_AND_PLAN.md
        ├── 02_POWERSHELL_STEP_BY_STEP.md             ← follow this in VS Code
        ├── 03_IMPLEMENTATION_SUMMARY_FOR_BONUS_REPORT.md   deliverable 7
        ├── 04_TEST_RESULTS.md                              deliverable 4
        ├── 05_PULL_REQUEST_DESCRIPTION.md
        └── 06_ORAL_DEFENSE_PREPARATION.md                  deliverable 8
```

## Deliverables checklist

| # | Deliverable | Status |
|---|---|---|
| 1 | GitHub branch link | Created when you push (guide Stage 7) |
| 2 | Full commit SHA | `git rev-parse HEAD` after your commits (Stage 10) |
| 3 | Pull Request link | Created in Stage 8 |
| 4 | Final test results | Recorded here: **785 passed, 0 failed**; re-run on your machine and CI (Stages 4, 9) |
| 5 | SRS v2.0 PDF | Ready |
| 6 | SDD v2.0 PDF | Ready |
| 7 | Implementation summary | Ready (`03_…`) |
| 8 | Oral defense preparation | Ready (`06_…`) |

Items 1–3 need your GitHub account, so they are produced by you with the commands in the guide. Commit with your own name and e-mail (Stage 6).

## Before you start

- Coordinate with **Seif** (his architecture-pattern branch was not in the Phase 5 archive) — guide Stage 1.
- Ask the **TA** to confirm that 22 + 5 = **27** functional requirements satisfies the rubric (noted in SRS v2.0).
- Ask **Seif and Mohab** to sign the review table in SDD v2.0 (Document Control).
