# Bonus Part 3: HTTP integration and coverage

CI runs the entire baseline and bonus suite against the isolated MySQL test
database, using Flask's real test client for HTTP integration tests. Coverage is
statement coverage, measured for the complete controllers and repositories
packages, without exclusions for uncovered application modules.

The gate independently requires 80% of statements in each layer, using exact
statement counts rather than rounded percentages; a strong result in one
layer cannot compensate for a weak result in the other. Missing nonempty
source modules cause verification to fail.

## Reproduce locally (optional if CI has run successfully)

Configure the isolated test database using the README, then run:

```powershell
python -m pip install -r requirements.txt -r requirements-coverage.txt
python -m pytest -q --cov=src.app.controllers --cov=src.app.repositories --cov-report=term-missing --cov-report=json:coverage.json
python tools/check_bonus_coverage.py coverage.json
```

## CI evidence for the bonus report

After merging the coverage PR, open the successful **Academic Planner CI**
workflow run for the final main commit. Expand both the test/coverage and
independent coverage gate steps. Capture the actual pytest summary, module
coverage table and the separate layer results; retain the run URL and
commit SHA. The JSON coverage report is downloadable as a workflow artifact.

The coverage percentage and final test counts must come from the successful
integrated run, not from estimated values or earlier branch results.
