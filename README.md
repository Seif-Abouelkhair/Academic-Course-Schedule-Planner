# Academic Course & Schedule Planner

**CSAI 203 — Introduction to Software Engineering | Fall 2026**
Zewail City of Science, Technology and Innovation — Dr. Mohamed Sami Rakha

The application helps students explore courses, check prerequisites, maintain academic records, organize semester schedules and monitor academic progress. Administrators manage the academic catalog, section offerings and academic policies. The system supports academic planning; it does not perform official course registration.

## Team

| Team member | Student ID | Phase 5 contribution |
|---|---|---|
| Seif Ahmed Abouelkhair | 202401936 | Project foundation, integration, deployment and CI/CD |
| Mohab Mohamed | 202401064 | FR-16–FR-20: academic calculations and administration |
| Eyad Mohamed | 202402463 | FR-13–FR-15 and FR-21–FR-22: timetable, alternatives, plan review, dashboard and graduation progress |

## Phase 5 status

The integrated implementation addresses FR-01 through FR-22. The merged baseline [f851bb1](https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/commit/f851bb1beaf941649a5be5bbece94fa3224266c0) passed **644 automated tests (0 failures, 0 skips reported)** in **92.57 seconds** on the team integration machine on 18 December 2026. [Academic Planner CI run #12](https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/actions/runs/50331307395) succeeded on that main commit. These are baseline results; check the newest CI run after subsequent changes.

The final-delivery branch adds the student personal-profile route and a safe HTTP 503 response for known temporary database-availability failures, with nine acceptance cases. The delivery-branch baseline passed 644 tests in 47.39 seconds; the focused GPA, schedule, RBAC and academic-administration run passed 104 tests in 18.67 seconds. The final post-correction regression passed **653 tests in 47.88 seconds (0 failed, 0 skipped reported)**; see `docs/evidence/pytest-results.txt`. The delivery changes were merged into main at `2a41cf308d448566efc5a9a7402661f4c77dc2e3`. Verify CI for the latest main commit before archiving.

The measured performance result was 200/200 authenticated local GET requests within 3 seconds (aggregate p95 0.01954 seconds); the timetable and conflict analysis met the 5-second target. The existing Docker database was backed up, upgraded through migrations 002 and 003, and retained its volume. Docker built and restarted successfully; the project team confirmed retained plans and academic records and Chrome operation. See `docs/evidence/` for recorded measurements and acceptance evidence.

Participant-based usability trials, full browser/device compatibility and independent manual acceptance of every SRS clause are not established by these results. The Phase 4 report is historical.

## Features

| SRS range | Functionality |
|---|---|
| FR-01–FR-03 | Student registration, login/logout, personal profile, role and ownership checks |
| FR-04–FR-07 | Course catalog, search and filters, course and section details, prerequisite eligibility |
| FR-08 | Completed-course academic records |
| FR-09–FR-12 | Semester plans, add/remove/replace sections, scheduling conflict checks |
| FR-13–FR-15 | Weekly timetable, alternative sections, saved-plan review |
| FR-16–FR-17 | Weighted semester and cumulative GPA, repeat policies, academic progress |
| FR-18–FR-20 | Course/section/capacity administration, prerequisite and grading configuration, audit and reports |
| FR-21–FR-22 | Student dashboard and graduation progress overview |
| FR-23–FR-24 | Bonus Part 2: academic record CSV export and semester timetable calendar (.ics) export |
| FR-25–FR-27 | Bonus Part 2: semester plan comparison, hypothetical GPA calculator and plan duplication |

## Bonus Part 2 — Requirements evolution (FR-23 to FR-27)

Branch `bonus/requirements-evolution` adds five functional requirements specified in SRS v2.0 (the 22 original requirements are preserved, giving 27 in total):

| FR | Feature | Route |
|---|---|---|
| FR-23 | Download own academic record as CSV (ownership enforced, CSV formula injection neutralized) | `GET /student/exports/academic-record.csv` |
| FR-24 | Export a plan's timetable as an iCalendar file using stored meeting times and term dates | `GET /student/exports/semester-plans/<plan_id>/calendar.ics` |
| FR-25 | Compare two own plans: sections, credit hours, conflicts, availability, differences | `GET /student/semester-plans/compare?first=&second=` |
| FR-26 | Hypothetical GPA using the existing GPAService and grading policies; nothing saved | `GET, POST /student/gpa-calculator` |
| FR-27 | Duplicate an own plan into a new draft with full re-validation in one transaction | `GET, POST /student/semester-plans/<plan_id>/duplicate` |

No database migration is needed. `tzdata` was added to `requirements.txt` so calendar time zones work on Windows. Documents: `docs/v2/CSAI203_SRS_v2_Team13_202401936.pdf` and `docs/v2/CSAI203_Design_v2_Team13_202401936.pdf`; diagrams and screenshots are in `docs/v2/`. The bonus regression run recorded **785 passed (653 existing + 132 new)**; see `docs/evidence/bonus-pytest-results.txt`.

## Technology and architecture

- Python 3.14, Flask 3.1.3, Flask-WTF and Jinja2
- MySQL 8.4 and mysql-connector-python
- HTML, CSS, JavaScript
- pytest, pytest-flask, Docker and GitHub Actions

The application follows MVC with additional service and repository layers. Controllers (Flask Blueprints) handle HTTP requests and enforce roles; services implement academic rules; repositories perform parameterized database operations; models represent domain data; Jinja templates and static assets render the user interface.

```text
Academic-Course-Schedule-Planner/
├── .github/workflows/ci.yml
├── database/
│   ├── schema.sql
│   ├── seed.sql
│   └── migrations/
├── deployment/README.md
├── docs/
│   ├── SRS.docx
│   ├── SDD.pdf
│   ├── Phase_4_Implementation_Report.docx
│   ├── testing-setup.md
│   ├── mohab-requirements-verification.md
│   └── evidence/
├── src/app/
│   ├── controllers/
│   ├── models/
│   ├── repositories/
│   ├── services/
│   ├── templates/
│   ├── static/
│   ├── utils/
│   ├── database.py
│   └── __init__.py
├── tests/
├── .env.example
├── .env.test.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── FinalReport.pdf
└── README.md
```

## Local setup (Windows PowerShell)

For a new checkout only:

```powershell
git clone https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner.git
cd Academic-Course-Schedule-Planner
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit the local, untracked `.env`: configure MySQL host, port, database name, database account, password and a private Flask secret key. Never commit credentials.

**Fresh database only:** import the current schema and then sample data using MySQL (from the project root):

```sql
SOURCE database/schema.sql;
SOURCE database/seed.sql;
```

Create a restricted application user with SELECT, INSERT, UPDATE and DELETE access on `academic_planner.*` and configure `.env` accordingly. Do not import seed data a second time into a populated database.

**Existing database:** back up and inspect its actual schema. Apply only the missing migrations in order. Migration 002 explicitly selects `academic_planner`; do not direct it blindly at a test database. Migration 003 applies once to a database at migration 002 and requires explicit target selection. It is not safe to rerun on a fresh final schema or a partially migrated database.

Start:

```powershell
python -m flask --app src.app:create_app run
```

Open http://127.0.0.1:5000. Use registered student accounts and the authorized seeded administrator for demonstration. For security, use the project's known fixture credentials only in the local demonstration database, never in production.

## User guide

**Student:** Register or sign in, select My Profile to review your own details, open the course catalog, inspect prerequisite eligibility, maintain completed courses, create a named plan for a term, add or replace eligible sections, view the timetable, save/review the plan, and open academic/graduation progress. An unverified prerequisite or missing meeting time is not silently treated as a passed check.

**Administrator:** Sign in with the administrator account, use the dashboard to manage courses and offerings, section meetings/capacity, prerequisites and grading scales. Review rule audit history and reports. Deactivate referenced courses rather than attempting unsafe deletion. The admin role is required for mutations.

GPA and graduation figures are estimates based on the stored academic record, active grading policies and mapped requirements; planned sections are not actual enrollment.

## Automated tests

Configure the dedicated `academic_planner_test` database and restricted `planner_test_user` using [testing setup](docs/testing-setup.md). Create `.env.test` from its template if needed. Keep test credentials separate from the development database.

```powershell
python -m pytest -q
```

Unit tests cover business logic, GPA, prerequisites, timetable conflicts, validation and policies. Integration tests cover Flask routes, authorization, MySQL transactions, plan persistence, administration and concurrency-related record integrity. The nine final acceptance tests cover student profile access and database-availability error handling. The final complete regression passed 653 tests in 47.88 seconds; see `docs/evidence/pytest-results.txt`. The test count is not itself proof of all NFRs.

## Docker deployment

Install/start Docker Desktop and set local `.env` using the example, including DB_PASSWORD, SECRET_KEY and MYSQL_ROOT_PASSWORD. Port 5000 (HTTP) and port 3307 (MySQL host mapping) must be available. Docker Compose sets the application's DB_HOST to `db` and DB_PORT to 3306 internally.

```powershell
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

Visit http://localhost:5000. See [deployment instructions](deployment/README.md).

```powershell
docker compose down
```

The named MySQL volume keeps data. Existing volumes do not automatically run new initialization scripts; inspect and migrate them safely. Do not remove valuable volumes. The container uses Flask's development server and is intended for course demonstration, not hardened public production.

## Continuous integration

[GitHub Actions](https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/actions) runs `.github/workflows/ci.yml`: Python 3.14, isolated MySQL 8.4, automated regression and Docker image build. The baseline workflow covers pushes to main and feature branches, and pull requests into main. Check the latest workflow and required trigger scope before release.

## Documentation and release evidence

- [SRS](docs/SRS.docx) and [SDD](docs/SDD.pdf)
- [Historical Phase 4 report](docs/Phase_4_Implementation_Report.docx)
- [Catalog guide](docs/course-catalog-guide.md)
- [Academic records guide](docs/academic-records-guide.md)
- [Semester planner](docs/semester-planner-guide.md)
- [Timetable and dashboard guide](docs/timetable-dashboard-guide.md)
- [Authorization guide](docs/authorization-guide.md)
- [Mohab's FR-16–FR-20 verification](docs/mohab-requirements-verification.md)

For the final course submission, include FinalReport.pdf in the reviewed main branch. The report must document testing and NFR evidence, user instructions, deployment, MVC, endpoints and schema. Once the final main commit is verified, generate the archive directly from Git:

```powershell
git switch main
git pull --ff-only origin main
git status --short
git rev-parse HEAD
git archive --format=zip --output="$HOME\Downloads\TeamID_Phase5.zip" HEAD
```

Replace TeamID with the assigned team identifier. Confirm that the archive contains the report, complete code, tests, Docker/CI configuration, schemas, sample data and non-secret templates; real environment files must remain excluded.

## Limitations

Planning and GPA estimates are not official university decisions. Availability depends on the stored section data rather than a live registration system. The measured performance workload was local, sequential and limited to seeded data; it does not establish production load or network latency. Participant-based usability, Edge/Firefox/Safari and explicit mobile compatibility remain unverified. Temporary database availability failures receive a retryable 503; production high availability is not claimed.
