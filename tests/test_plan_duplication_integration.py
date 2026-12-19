"""FR-27: Flask test-client integration tests for plan duplication,
including database transaction rollback."""

from datetime import date

import pytest
from mysql.connector import Error as DatabaseError
from mysql.connector.errors import IntegrityError

import src.app.services.semester_plan_service as semester_plan_service
from src.app.repositories.semester_plan_repository import SemesterPlanRepository

from requirements_evolution_support import (
    ADMIN_EMAIL,
    EYAD_EMAIL,
    EYAD_PLAN_ID,
    EYAD_STUDENT_ID,
    MOHAB_MAIN_PLAN_ID,
    MOHAB_STUDENT_ID,
    EligiblePrerequisiteService,
    get_csrf_token,
    login,
    page_text,
    plan_rows,
    planned_section_ids,
    restore_planning_data,
    run_sql,
    snapshot_planning_data
)


def duplicate_url(plan_id):

    return f"/student/semester-plans/{plan_id}/duplicate"


@pytest.fixture(autouse=True)
def restore_data(app):

    snapshot = snapshot_planning_data(app)
    yield
    restore_planning_data(app, snapshot)


# Seed plans are for Fall 2026; a fixed date keeps the term open for planning.
@pytest.fixture(autouse=True)
def planning_date(monkeypatch):

    monkeypatch.setattr(
        semester_plan_service.SemesterPlanService,
        "_today",
        staticmethod(lambda: date(2026, 12, 5))
    )


@pytest.fixture
def eyad_client(client, monkeypatch):

    monkeypatch.setattr(
        semester_plan_service,
        "load_prerequisite_service",
        lambda: EligiblePrerequisiteService()
    )

    login(client, EYAD_EMAIL)

    return client


def post_duplicate(client, plan_id, name):

    token = get_csrf_token(client.get(duplicate_url(plan_id)))

    return client.post(
        duplicate_url(plan_id),
        data={"plan_name": name, "csrf_token": token}
    )


def original_state(app):

    return (
        run_sql(app, "SELECT * FROM SemesterPlans WHERE plan_id = %s", (EYAD_PLAN_ID,)),
        planned_section_ids(app, EYAD_PLAN_ID),
    )


def test_duplicate_creates_a_new_draft_with_the_same_sections(app, eyad_client):

    before = original_state(app)

    response = post_duplicate(eyad_client, EYAD_PLAN_ID, "Fall 2026 - Copy")

    assert response.status_code == 302

    new_plans = [p for p in plan_rows(app, EYAD_STUDENT_ID) if p["plan_id"] != EYAD_PLAN_ID]

    assert len(new_plans) == 1

    new_plan = new_plans[0]

    assert new_plan["plan_name"] == "Fall 2026 - Copy"
    assert new_plan["term_id"] == 3
    assert new_plan["is_preferred"] == 0
    assert response.headers["Location"].endswith(f"/student/semester-plans/{new_plan['plan_id']}")
    assert planned_section_ids(app, new_plan["plan_id"]) == {1, 5, 11}

    # FR-15 baseline recorded for the new draft.
    baseline = run_sql(
        app,
        "SELECT reviewed_at, reviewed_available_seats FROM PlannedSections WHERE plan_id = %s",
        (new_plan["plan_id"],)
    )
    assert all(row["reviewed_at"] is not None for row in baseline)

    # The original plan is untouched, including its preferred flag.
    assert original_state(app) == before

    page = page_text(eyad_client.get(response.headers["Location"]))
    assert "was duplicated as \"Fall 2026 - Copy\" with 3 section(s)" in page


def test_duplicate_form_suggests_a_name(eyad_client):

    page = page_text(eyad_client.get(duplicate_url(EYAD_PLAN_ID)))

    assert 'value="Copy of Fall 2026 - Main Plan"' in page


@pytest.mark.parametrize("name, message", [
    ("", "Please enter a name for the new plan."),
    ("x" * 101, "Plan name must not exceed 100 characters."),
    ("Fall 2026 - Main Plan", "You already have a plan named"),
    ("fall 2026 - main plan", "You already have a plan named"),
])
def test_invalid_new_name_creates_nothing(app, eyad_client, name, message):

    before = plan_rows(app, EYAD_STUDENT_ID)

    response = post_duplicate(eyad_client, EYAD_PLAN_ID, name)

    assert response.status_code == 200
    assert message in page_text(response)
    assert plan_rows(app, EYAD_STUDENT_ID) == before


def test_unavailable_section_blocks_duplication(app, eyad_client):

    run_sql(app, "UPDATE Sections SET available_seats = 0 WHERE section_id = 11")

    before = original_state(app)
    plans_before = plan_rows(app, EYAD_STUDENT_ID)

    page = page_text(post_duplicate(eyad_client, EYAD_PLAN_ID, "Blocked copy"))

    assert "could not be duplicated" in page
    assert "DSAI302 - Section 01 has no available seats." in page
    assert plan_rows(app, EYAD_STUDENT_ID) == plans_before
    assert original_state(app) == before


def test_ineligible_course_blocks_duplication(app, client, monkeypatch):

    class Ineligible(EligiblePrerequisiteService):
        result = {"status": "ineligible", "unmet": [{"course_code": "CSAI102"}], "reasons": []}

    monkeypatch.setattr(semester_plan_service, "load_prerequisite_service", lambda: Ineligible())

    login(client, EYAD_EMAIL)

    before = plan_rows(app, EYAD_STUDENT_ID)

    page = page_text(post_duplicate(client, EYAD_PLAN_ID, "Ineligible copy"))

    assert "You do not meet the prerequisites" in page
    assert plan_rows(app, EYAD_STUDENT_ID) == before


def test_conflicting_sections_block_duplication(app, eyad_client):

    # Section 3 (CSAI204-01, Sun/Tue 10:00-11:30) overlaps section 1.
    run_sql(app, "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, 3)", (EYAD_PLAN_ID,))

    before = plan_rows(app, EYAD_STUDENT_ID)

    page = page_text(post_duplicate(eyad_client, EYAD_PLAN_ID, "Conflict copy"))

    assert "Schedule conflict:" in page
    assert plan_rows(app, EYAD_STUDENT_ID) == before


def test_other_students_plan_cannot_be_duplicated(app, eyad_client):

    assert eyad_client.get(duplicate_url(MOHAB_MAIN_PLAN_ID)).status_code == 404

    token = get_csrf_token(eyad_client.get(duplicate_url(EYAD_PLAN_ID)))

    response = eyad_client.post(
        duplicate_url(MOHAB_MAIN_PLAN_ID),
        data={"plan_name": "Stolen copy", "csrf_token": token}
    )

    assert response.status_code == 404
    assert not [p for p in plan_rows(app, EYAD_STUDENT_ID) if p["plan_name"] == "Stolen copy"]
    assert not [p for p in plan_rows(app, MOHAB_STUDENT_ID) if p["plan_name"] == "Stolen copy"]


def test_post_without_csrf_token_is_rejected(app, eyad_client):

    before = plan_rows(app, EYAD_STUDENT_ID)

    response = eyad_client.post(duplicate_url(EYAD_PLAN_ID), data={"plan_name": "No token"})

    assert response.status_code == 400
    assert plan_rows(app, EYAD_STUDENT_ID) == before


def test_duplicate_requires_student_login(client):

    response = client.get(duplicate_url(EYAD_PLAN_ID))

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]

    login(client, ADMIN_EMAIL)

    assert client.get(duplicate_url(EYAD_PLAN_ID)).status_code == 403


def test_database_failure_is_handled_safely(app, eyad_client, monkeypatch):

    def fail(*args, **kwargs):
        raise DatabaseError(msg="simulated failure", errno=1205)

    monkeypatch.setattr(SemesterPlanRepository, "duplicate_plan", fail)

    before = plan_rows(app, EYAD_STUDENT_ID)

    response = post_duplicate(eyad_client, EYAD_PLAN_ID, "Failing copy")

    assert response.status_code == 200
    assert "The plan could not be duplicated. Please try again." in page_text(response)
    assert plan_rows(app, EYAD_STUDENT_ID) == before


# ----------------------------------------------------------------------
# Repository transaction rollback
# ----------------------------------------------------------------------

def test_rollback_when_a_section_insert_fails(app):

    before = plan_rows(app, EYAD_STUDENT_ID)
    pairs_before = run_sql(app, "SELECT plan_id, section_id FROM PlannedSections")

    # Expected IDs match the source, so the copy proceeds: the new plan row
    # and its sections are inserted, then a later statement in the same
    # transaction fails on a foreign key (section 999999 does not exist).
    expected = sorted(planned_section_ids(app, EYAD_PLAN_ID))

    def failing_baseline(cursor, plan_id, student_id, section_id=None):
        cursor.execute(
            "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, %s)",
            (plan_id, 999999)
        )

    with app.app_context():

        repository = SemesterPlanRepository()
        repository._record_review_baseline = failing_baseline

        with pytest.raises(IntegrityError):
            repository.duplicate_plan(
                EYAD_PLAN_ID, EYAD_STUDENT_ID, "Rollback copy", expected
            )

    # Nothing from the failed copy remains: no plan row, no section rows.
    assert plan_rows(app, EYAD_STUDENT_ID) == before
    assert run_sql(app, "SELECT plan_id, section_id FROM PlannedSections") == pairs_before
    assert not run_sql(
        app, "SELECT plan_id FROM SemesterPlans WHERE plan_name = 'Rollback copy'"
    )


def test_rollback_when_source_changed_after_validation(app):

    before = plan_rows(app, EYAD_STUDENT_ID)

    with app.app_context():

        result = SemesterPlanRepository().duplicate_plan(
            EYAD_PLAN_ID, EYAD_STUDENT_ID, "Stale copy", [1, 5]
        )

    assert result is None
    assert plan_rows(app, EYAD_STUDENT_ID) == before


def test_repository_refuses_a_plan_owned_by_another_student(app):

    with app.app_context():

        result = SemesterPlanRepository().duplicate_plan(
            MOHAB_MAIN_PLAN_ID, EYAD_STUDENT_ID, "Not mine", [1, 5, 7]
        )

    assert result is None
    assert not run_sql(app, "SELECT plan_id FROM SemesterPlans WHERE plan_name = 'Not mine'")
