# Bonus integrated CI verification

**Implementation commit:** `4ee9362889d871e2f3cb3f7045e8fad6edb33eac` (main)

**Workflow:** [Academic Planner CI #25](https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/actions/runs/50422262648)
**Job:** [test-and-build](https://github.com/Seif-Abouelkhair/Academic-Course-Schedule-Planner/actions/runs/50422262648/job/155575188675)
**Date:** 19 December 2026

The supplied GitHub Actions screenshots record a successful workflow (1m 55s), on
main after merging PR #16. The test output is **804 passed in 56.59s**; no
failed or skipped tests are reported. The coverage gate, coverage artifact
upload and Docker build steps succeeded.

| Layer | Covered statements | Total statements | Coverage | Threshold | Outcome |
|---|---:|---:|---:|---:|---|
| Controllers | 542 | 575 | 94.26% | 80% | PASS |
| Repositories | 520 | 539 | 96.47% | 80% | PASS |
| Combined measured layers | 1062 | 1114 | 95.33% (95% rounded in CI) | Not used as substitute for each layer | PASS |

## Screenshot evidence

- `bonus-ci-summary.png`: run success and independent controller/repository gates.
- `bonus-ci-controller-coverage.png`: pytest-cov command and controller output.
- `bonus-ci-repository-and-tests.png`: repository output, 804-test result and successful remaining steps.

Screenshots are supplied by the team representative from the verified run,
with unrelated browser tabs, address bar and taskbar excluded. Workflow URLs
above retain attribution. Evidence measures statement coverage of the
controller and repository packages, not total application or branch coverage.

CI code snapshot predates the final documentation-only branch. Verify the
final main workflow again following the report/diagram merge.
