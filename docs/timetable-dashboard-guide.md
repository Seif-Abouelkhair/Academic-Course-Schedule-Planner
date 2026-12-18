# Timetable, Alternatives, Saved Plans and Dashboard Guide

## Academic Course & Schedule Planner - CSAI 203 Phase 5

Branch: `feature/eyad-timetable-dashboard`

## 1. Requirements and code

| Requirement | Main code | Tests |
|---|---|---|
| FR-13 Generate Conflict-Free Timetable | `timetable_layout_service.py`, `ScheduleService.build_weekly_timetable` | `test_timetable_layout.py` |
| FR-14 Suggest Alternative Sections | `alternative_section_service.py`, `ScheduleService.suggest_alternatives` | `test_alternative_section_service.py` |
| FR-15 Save and Reopen Plans | `plan_review_service.py`, `SemesterPlanService.save_plan` | `test_plan_review_service.py` |
| FR-21 Display Visual Academic Dashboard | `dashboard_service.py` | `test_dashboard_service.py` |
| FR-22 Display Graduation Progress Overview | `graduation_service.py`, `degree_requirement_repository.py` | `test_graduation_service.py` |

`test_phase5_integration.py` covers all five with the MySQL test database.

## 2. New routes (student role required)

| Method | URL | Purpose |
|---|---|---|
| POST | `/student/semester-plans/<plan_id>/save` | Save a plan (FR-15) |
| GET | `/student/graduation-progress` | Graduation progress (FR-22) |

`/student/dashboard` and the plan and timetable pages keep their addresses.

## 3. Database change

FR-15 must report when capacity changed after a plan was saved, so the saved
values have to be stored. `PlannedSections` has four new optional columns:
`reviewed_at`, `reviewed_capacity`, `reviewed_available_seats` and
`reviewed_meetings`.

- **New database:** import `schema.sql` and `seed.sql`. Do not run the migration.
- **Existing database:** run `database/migrations/002_plan_review_baseline.sql`
  once, as the MySQL root user, on the development **and** test databases.

```powershell
$mysql = "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe"

# Development database
& $mysql -u root -p --execute="SOURCE database/migrations/002_plan_review_baseline.sql"

# Test database
(Get-Content database/migrations/002_plan_review_baseline.sql -Raw).Replace('academic_planner', 'academic_planner_test') | Set-Content -Encoding ascii "$env:TEMP\planner_test_002.sql"
$path = "$env:TEMP\planner_test_002.sql".Replace('\', '/')
& $mysql -u root -p --execute="SOURCE $path"
```

Without the migration, plan pages fail with `Unknown column 'ps.reviewed_at'`.

## 4. Rules

**FR-13**
- Classes are placed by day and time. Overlapping classes appear side by side.
- Each course in a plan has its own colour, for up to eight courses.
- A timetable is conflict-free only when every section has complete meeting times.

**FR-14**
- Suggestions appear when a section is refused, or when a saved section
  conflicts, is inactive, is full, or has unknown seat availability.
- An alternative must be an active section of the same course and term, with
  confirmed seats and no conflict with the other planned sections.
- If a meeting time is missing, the alternative is labelled Unverified.
- The server repeats every check when the student selects an alternative.

**FR-15**
- Sections are stored as soon as they are added. Save Plan records the
  last-updated time and accepts the current section details.
- Changes to capacity, seats or meetings are reported until the plan is saved.
- Inactive, full or unconfirmed sections stay flagged until the problem ends.

**FR-21**
- Every figure comes from the existing GPA, progress, graduation and plan
  services. Charts are HTML, CSS and SVG, so no external library is needed.
- The current plan is the preferred plan of the nearest term that has not
  ended. If none is preferred, the first plan of that term is used.

**FR-22**
- Failed courses earn no credits and repeated passes count once (FR-08 policy).
- The database does not mark linked courses as compulsory, so a requirement is
  complete when its required credit hours are earned.
- Extra credits in one requirement do not fill another requirement.

## 5. Known limitations

- The sample DSAI data links 36 credit hours of courses to 144 required credit
  hours. The graduation page reports these results as partially available.
- No SRS requirement provides a screen for editing degree requirements.
