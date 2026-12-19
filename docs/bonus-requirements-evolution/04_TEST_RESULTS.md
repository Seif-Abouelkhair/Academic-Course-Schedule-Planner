# 04 — Test Results

## Recorded results (preparation environment, 18 December 2026)

| Run | Result |
|---|---|
| Baseline, Phase 5 tree before any change | **653 passed**, 0 failed (58.69 s) |
| New FR-23–FR-27 test files only | **132 passed**, 0 failed |
| Complete regression after the changes (`python -m pytest -q`) | **785 passed**, 0 failed (80.57 s; repeated: 68.74 s) |

Environment: Python 3.13.18, MySQL 8.0.46, Flask 3.1.3, pytest 9.2.0, mysql-connector-python 26.10.0, test database built from `database/schema.sql` and `database/seed.sql` exactly as the CI workflow does. The full output, including every new test name, is in `docs/evidence/bonus-pytest-results.txt`.

> These numbers come from the preparation environment, not from the team machine or GitHub Actions. Re-run in the team environment (Python 3.14, MySQL 8.4) and confirm CI on the pull request, then record those results as the final ones. If Seif's 10 architecture tests are already on `main`, expect **795 passed**.

## New test files

| File | Type | Tests | What it proves |
|---|---|---|---|
| `test_academic_record_export_service.py` | Unit | 21 | Every formula trigger neutralized; safe values unchanged; header and term ordering; only the requested student read; quoting of commas/quotes/newlines; empty export; file-name sanitizing |
| `test_academic_record_export_integration.py` | Integration | 7 | Exact seeded rows for Eyad; Mohab sees only his; query-string id ignored; 302 anonymous; 403 admin; stored `=HYPERLINK` neutralized; button on page |
| `test_calendar_export_service.py` | Unit | 16 | RFC 5545 escaping and 75-octet folding (Arabic text); first weekday; DTSTART/DTEND/RRULE UNTIL; DST transition in VTIMEZONE; unverified sections skipped; ownership; floating-time fallback; meetings after term end skipped |
| `test_calendar_export_integration.py` | Integration | 7 | 5 events with seeded times and term dates; 404 for Mohab's plan; 302/403; no-meeting plan redirects with message; mixed plan omits a section; button on page |
| `test_plan_comparison_service.py` | Unit | 13 | Invalid selections; difference classes; credit totals; conflicts per plan; availability states; different terms; ownership |
| `test_plan_comparison_integration.py` | Integration | 10 | Seeded comparison; conflict and full-section display; cross-student 404; 4 invalid inputs; 302/403; read-only check; form on list page |
| `test_hypothetical_gpa_service.py` | Unit | 16 | 3.46 → 3.66 projection; equals GPAService; blanks; case; invalid grade; empty; foreign course ids ignored; ownership; exclusion policy; latest vs all attempts; same-term recorded course hidden; no scale; no records; no writes |
| `test_hypothetical_gpa_integration.py` | Integration | 10 | Courses and grades listed; projection; records unchanged; partial grades 3.22; invalid grade; empty; 404 GET/POST; 400 without CSRF; plan required; 302/403 |
| `test_plan_duplication_service.py` | Unit | 16 | Successful copy; suggested name; 3 invalid names; duplicate name; ownership; ended term; full / unconfirmed / inactive / ineligible / conflicting sections; empty plan; changed source; duplicate-key race; database failure |
| `test_plan_duplication_integration.py` | Integration | 16 | New draft equals source and has review baseline; original unchanged; suggested name; 4 invalid names; full section; ineligible; conflict; cross-student 404; 400 without CSRF; 302/403; simulated DB error; **rollback after failed insert**; **rollback when source changed**; repository refuses foreign plan |

Shared helpers: `tests/requirements_evolution_support.py` (not collected by pytest). Every integration file snapshots and restores plans, planned sections, sections, records and courses, so the shared test database stays as seeded.

## Reproduce

```powershell
python -m pytest -q
python -m pytest -v tests/test_plan_duplication_integration.py -k rollback
```
