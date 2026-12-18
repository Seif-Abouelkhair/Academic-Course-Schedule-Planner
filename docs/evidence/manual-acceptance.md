# Phase 5 manual acceptance evidence

Date: 18 December 2026
Branch: feature/seif-phase5-final-delivery
Integrated baseline: f851bb1beaf941649a5be5bbece94fa3224266c0

## Team-reported observations

| Check | Result | Evidence / scope |
|---|---|---|
| Existing Docker database upgrade | Passed | Backup 23,967 bytes outside Git; applied migrations 002 then 003; verified new columns and AcademicRuleAudit; original volume retained. |
| Docker build and startup | Passed | Engine 29.10.2, Compose 5.8.1; app root HTTP 200; MySQL service healthy. |
| Normal web restart | Passed | HTTP 200 after restart; contributor confirmed same saved plan and academic records. |
| Student profile | Expected corrected behavior confirmed | New endpoint /student/profile; acceptance tests in tests/test_final_acceptance.py. |
| Temporary DB outage | Expected corrected behavior confirmed | Initial isolated outage returned 500; correction provides safe 503 and Retry-After. The real database was not stopped for this simulation. |
| Chrome | Passed, team-reported | Version, viewport and individual task outcomes not supplied. |
| Post-correction regression | Exact count not yet supplied in conversation | See actual docs/evidence/pytest-results.txt; do not substitute earlier baseline. |
| Local performance | Passed for sampled scope | 200/200 requests within 3 seconds; p95 0.01954 seconds; timetable and conflict-analysis target met; see phase5-nfr-results.json. |

## Remaining acceptance records

Fill only with actual observations. Do not invent participants, browser passes or screenshots.

### Usability (NFR-02)

Record anonymous participants completing representative catalog, planning and academic-progress tasks without help. The SRS target is at least 80% of participants completing the core tasks unaided.

| Participant code | Catalog / search | Create and review plan | Progress / GPA | All tasks unaided? |
|---|---|---|---|---|
| Not recorded | | | | |

Actual completion rate = number completing the agreed tasks unaided / number of participating students × 100%.

### Browser/device coverage (NFR-05)

| Browser/device | Version / viewport | Catalog, plan, profile, GPA | Result |
|---|---|---|---|
| Chrome | Not recorded | Individual steps not recorded | Reported working |
| Edge | | | Not verified |
| Firefox | | | Not verified |
| Safari | | | Not verified |
| Mobile | | | Not verified |

### Reliability (NFR-03)

Restart with retained plan and academic records: confirmed by team.
Logout/login with the same saved data and separate recorded acceptance outcomes: not explicitly evidenced in the conversation.

### Final delivery verification

- Final code regression: see actual pytest-results.txt.
- Final-delivery PR and merged-main CI: verify through GitHub Actions on corresponding revisions.
- Final ZIP: generate from the reviewed and verified main commit, not the working directory.

No personal academic data, actual credentials, database dump or sensitive screenshots belong in the delivery.
