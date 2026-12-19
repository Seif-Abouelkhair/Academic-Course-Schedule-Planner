# 02 — Step-by-Step Guide (VS Code PowerShell terminal)

Follow the stages in order. **Stop at each ✅ CHECKPOINT** and compare your output with the expected output before continuing.

Paths used below — change them to yours:

```powershell
$repo = "C:\Users\<you>\Documents\Academic-Course-Schedule-Planner"   # your clone
$pkg  = "C:\Users\<you>\Downloads\CSAI203_Bonus_Part2_Requirements_Evolution"   # unzipped package
```

The package contains:

- `bonus-requirements-evolution.patch` — every code, test and document change against the Phase 5 tree
- `CHANGED_FILES.txt` — the list of files the patch adds or modifies
- `Academic-Course-Schedule-Planner\` — the complete project with the changes already applied (for reference or manual copy)

---

## Stage 0 — Prerequisites (one time)

```powershell
git --version
python --version          # 3.14.x for the team environment
mysql --version           # 8.4.x
cd $repo
git remote -v             # origin -> github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner
```

`.env.test` must already exist and point to `academic_planner_test` / `planner_test_user` (see `docs/testing-setup.md`).

---

## Stage 1 — Latest `main`, coordinate with Seif, create the branch

```powershell
cd $repo
git status                            # must say "nothing to commit, working tree clean"
git switch main
git fetch origin --prune
git pull --ff-only origin main
git log --oneline -8
git branch -r                         # look for Seif's architecture branch
git ls-remote --heads origin bonus/requirements-evolution   # should print nothing
```

**Coordinate with Seif before going on.** Ask him: *"Is your Application Factory / Blueprints / Repository / Strategy / Adapter work (with its 10 tests) merged into main? If not, which branch should I base on?"*

- If it is merged: continue from `main`.
- If he asks you to build on his branch: `git switch -c bonus/requirements-evolution origin/<his-branch>` instead of the command below, and tell him the PR will contain his commits too.

```powershell
git switch -c bonus/requirements-evolution
python -m pytest -q
```

✅ **CHECKPOINT 1** — expected: `653 passed` (or `663 passed` if Seif's 10 tests are already on `main`). Record the number; it is your baseline. Do not continue if anything fails on the untouched branch.

---

## Stage 2 — Apply the changes

### 2.1 Recommended: apply the patch

```powershell
cd $repo
git apply --check --whitespace=nowarn "$pkg\bonus-requirements-evolution.patch"
git apply --3way --whitespace=nowarn "$pkg\bonus-requirements-evolution.patch"
git status
```

Expected `git status`: 10 modified files and the new files listed in `CHANGED_FILES.txt` (5 services, 2 controllers, 3 templates, 1 CSS file, 11 test files, `docs/v2/…`, `docs/bonus-requirements-evolution/…`, `docs/evidence/bonus-pytest-results.txt`).

If `--check` reports line-ending problems, retry with `--ignore-whitespace`:

```powershell
git apply --3way --ignore-whitespace "$pkg\bonus-requirements-evolution.patch"
```

### 2.2 If the patch conflicts (Seif changed the same files)

`git apply --3way` leaves conflict markers (`<<<<<<<`) in the affected file. Open it in VS Code, keep **both** sides, then `git add <file>`. The only edits this work makes to shared files are small:

| File | Our change — keep it inside Seif's version |
|---|---|
| `src/app/__init__.py` | Import and register `export_bp` and `gpa_calculator_bp`; add `app.config["CALENDAR_TIMEZONE"] = os.getenv("CALENDAR_TIMEZONE", "Africa/Cairo")` |
| `src/app/controllers/semester_plan_controller.py` | Two imports and two routes: `compare_plans()` and `duplicate_plan()` |
| `src/app/services/semester_plan_service.py` | New method `validate_section_for_plan()` (delegates to `_validate_candidate`) |
| `src/app/repositories/semester_plan_repository.py` | New method `duplicate_plan()` |
| `requirements.txt` | `tzdata==2025.2` |
| 3 student templates, `README.md`, `docs/README.md` | Buttons, compare form, documentation lines |

If Seif moved blueprint registration into a separate module (for example a `register_blueprints(app)` function), add the two new blueprints there instead of in `create_app()`.

### 2.3 Fallback: copy files manually

Use this only if the patch cannot be applied. New files can be copied directly; **modified** files must be merged by hand (table above) if `main` changed them after Phase 5.

```powershell
cd $repo
$src = "$pkg\Academic-Course-Schedule-Planner"
Get-Content "$pkg\CHANGED_FILES.txt" | ForEach-Object {
    $dest = Join-Path $repo $_
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Copy-Item (Join-Path $src $_) $dest -Force
}
git status
git diff --stat
```

✅ **CHECKPOINT 2** — send `git status` and `git diff --stat`. Expected diff stat for modified files: 10 modified files; no deletions of existing tests.

---

## Stage 3 — Install the new dependency

```powershell
python -m pip install -r requirements.txt
python -c "from zoneinfo import ZoneInfo; print(ZoneInfo('Africa/Cairo'))"
```

Expected: `Africa/Cairo`. (On Windows this needs `tzdata`, which is now in `requirements.txt`.)

---

## Stage 4 — Run the tests

### 4.1 New tests first

```powershell
python -m pytest -q tests/test_academic_record_export_service.py tests/test_academic_record_export_integration.py `
    tests/test_calendar_export_service.py tests/test_calendar_export_integration.py `
    tests/test_plan_comparison_service.py tests/test_plan_comparison_integration.py `
    tests/test_hypothetical_gpa_service.py tests/test_hypothetical_gpa_integration.py `
    tests/test_plan_duplication_service.py tests/test_plan_duplication_integration.py
```

Expected: `132 passed`.

### 4.2 Complete regression (required by the rubric)

```powershell
python -m pytest -q | Tee-Object -FilePath "$env:TEMP\bonus-pytest.txt"
```

Expected: `785 passed` (653 + 132), or `795 passed` if Seif's 10 tests are on your base. **0 failed.**

Then put **your own** result into the evidence file (replace the preparation-environment numbers with yours):

```powershell
python --version; mysql --version
notepad docs\evidence\bonus-pytest-results.txt
```

✅ **CHECKPOINT 3** — send the last 3 lines of the pytest output. Do not continue with any failure. Never edit or delete an existing test to make it pass.

---

## Stage 5 — Manual smoke test (5 minutes)

```powershell
python -m flask --app src.app:create_app run
```

Open http://127.0.0.1:5000 and sign in with a local demo student account.

| FR | Where | Check |
|---|---|---|
| FR-23 | Completed Courses → **Download CSV** | File opens in Excel with your records only |
| FR-24 | Semester Plans → Open → **Export to Calendar (.ics)** | Import into Google/Outlook calendar: weekly classes from the term start to the term end |
| FR-25 | Semester Plans → **Compare Two Plans** | Totals, sections, seats, "Different section"/"Only in…" badges |
| FR-26 | Completed Courses → **What-if GPA** → choose plan → grades → **Estimate GPA** | Current / projected / term GPA; Completed Courses unchanged afterwards |
| FR-27 | Plan → **Duplicate Plan** → name → **Duplicate Plan** | New plan opens with the same sections; original unchanged |

Stop the server with `Ctrl+C`. Delete any test plans you created in your development database if you do not want to keep them.

✅ **CHECKPOINT 4** — all five checks behave as described.

---

## Stage 6 — Commit with your own GitHub account

```powershell
git config user.name                     # must print your name
git config user.email                    # must be the e-mail linked to YOUR GitHub account
# if not:
git config user.name "Eyad Mohamed"
git config user.email "<your-github-email>"
```

Three focused commits:

```powershell
git add src requirements.txt
git commit -m "feat: add FR-23 to FR-27 (CSV export, calendar export, plan comparison, hypothetical GPA, plan duplication)"

git add tests
git commit -m "test: add unit and integration tests for FR-23 to FR-27 (132 tests)"

git add docs README.md
git commit -m "docs: add SRS v2.0, SDD v2.0, traceability matrix, evidence and bonus documentation"

git status                                # clean
git log --oneline -4
```

---

## Stage 7 — Push the bonus branch

```powershell
git push -u origin bonus/requirements-evolution
```

Branch link (deliverable 1):
`https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/tree/bonus/requirements-evolution`

---

## Stage 8 — Pull Request to `main`

With GitHub CLI:

```powershell
gh auth status
gh pr create --base main --head bonus/requirements-evolution `
    --title "Bonus Part 2: Requirements evolution — FR-23 to FR-27, SRS v2.0 and SDD v2.0" `
    --body-file docs/bonus-requirements-evolution/05_PULL_REQUEST_DESCRIPTION.md
gh pr view --web
```

Or on github.com: **Compare & pull request**, base `main`, compare `bonus/requirements-evolution`, paste `05_PULL_REQUEST_DESCRIPTION.md` as the description. Add Seif and Mohab as reviewers.

---

## Stage 9 — Verify GitHub Actions

The workflow runs for pull requests to `main` (a push to `bonus/**` alone does not trigger it).

```powershell
gh pr checks --watch
```

Expected: **Academic Planner CI / test-and-build — pass** (tests on MySQL 8.4 and Docker build). If it fails, open the log (`gh run view --log-failed`), fix on the same branch, commit, push; the PR re-runs.

✅ **CHECKPOINT 5** — CI green.

---

## Stage 10 — Collect the deliverables

```powershell
git rev-parse HEAD                         # deliverable 2: full commit SHA
gh pr view --json url --jq .url            # deliverable 3: PR link
```

| # | Deliverable | Where |
|---|---|---|
| 1 | Branch link | Stage 7 |
| 2 | Full commit SHA | `git rev-parse HEAD` |
| 3 | PR link | Stage 10 |
| 4 | Final test results | Stage 4 output + `docs/evidence/bonus-pytest-results.txt` + CI run link |
| 5 | SRS v2.0 PDF | `docs/v2/CSAI203_SRS_v2_Team13_202401936.pdf` |
| 6 | SDD v2.0 PDF | `docs/v2/CSAI203_Design_v2_Team13_202401936.pdf` |
| 7 | Implementation summary | `docs/bonus-requirements-evolution/03_IMPLEMENTATION_SUMMARY_FOR_BONUS_REPORT.md` |
| 8 | Oral defense preparation | `docs/bonus-requirements-evolution/06_ORAL_DEFENSE_PREPARATION.md` |

File names use Team ID `Team13` and Representative ID `202401936` (from the Phase 5 archive name). If your TA expects a different Team ID format, rename with `git mv` before the final commit.

---

## Stage 11 — Merge with Seif (do not delete the branch)

Seif (repository owner) merges after review and green CI:

```powershell
gh pr merge --merge          # no --delete-branch
```

On the website: **Merge pull request** → **Confirm merge**, and do **not** click **Delete branch**. Afterwards:

```powershell
git switch main
git pull --ff-only origin main
python -m pytest -q
gh run list --branch main --limit 3      # CI on main after the merge
git ls-remote --heads origin bonus/requirements-evolution   # branch still exists
```

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `ZoneInfoNotFoundError` | `pip install -r requirements.txt` (installs `tzdata`) |
| Integration tests fail with "plan not available for planning" | The duplication tests pin the date; if you see this elsewhere, your seed data may differ from `database/seed.sql` |
| Many integration tests fail at once | Test DB not fresh or `.env.test` wrong — recreate `academic_planner_test` from `schema.sql` + `seed.sql` |
| `400 Bad Request` in the browser on POST | Page opened before a server restart; reload the page to get a new CSRF token |
| Patch conflict in `src/app/__init__.py` | See §2.2 — keep Seif's version and add the two blueprint registrations |
