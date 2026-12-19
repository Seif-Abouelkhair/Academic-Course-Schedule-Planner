"""FR-26: Flask test-client integration tests for the hypothetical GPA calculator."""

import re

import pytest

from requirements_evolution_support import (
    ADMIN_EMAIL,
    EYAD_EMAIL,
    EYAD_PLAN_ID,
    EYAD_STUDENT_ID,
    MOHAB_MAIN_PLAN_ID,
    get_csrf_token,
    login,
    page_text,
    restore_planning_data,
    run_sql,
    snapshot_planning_data
)


CALCULATOR_URL = "/student/gpa-calculator"

# Seed plan 3 courses: CSAI203 (4), MATH303 (9), DSAI302 (12).
ALL_A = {"grade_4": "A", "grade_9": "A", "grade_12": "A"}


@pytest.fixture(autouse=True)
def restore_data(app):

    snapshot = snapshot_planning_data(app)
    yield
    restore_planning_data(app, snapshot)


def stat(page, element_id):

    match = re.search(rf'id="{element_id}">\s*([^<\s]+)', page)

    return match.group(1) if match else None


def submit(client, data, plan_id=EYAD_PLAN_ID):

    token = get_csrf_token(client.get(f"{CALCULATOR_URL}?plan_id={plan_id}"))

    return client.post(
        CALCULATOR_URL,
        data={"plan_id": str(plan_id), "csrf_token": token, **data}
    )


def test_calculator_lists_planned_courses_and_scale_grades(client):

    login(client, EYAD_EMAIL)

    page = page_text(client.get(f"{CALCULATOR_URL}?plan_id={EYAD_PLAN_ID}"))

    for code in ("CSAI203", "MATH303", "DSAI302"):
        assert code in page

    assert 'name="grade_4"' in page
    assert "A- (3.70)" in page
    assert "F (0.00)" in page


def test_projection_matches_configured_grading_policy(client):

    login(client, EYAD_EMAIL)

    response = submit(client, ALL_A)

    assert response.status_code == 200

    page = page_text(response)

    # Eyad's seeded CGPA is 3.46; three A grades (9 hours) give 87.9/24 = 3.66.
    assert stat(page, "current-cgpa") == "3.46"
    assert stat(page, "projected-cgpa") == "3.66"
    assert stat(page, "projected-term-gpa") == "4.00"
    assert "+0.20" in page
    assert "Standard 4.0 Scale" in page


def test_hypothetical_grades_are_never_saved(app, client):

    def records():
        return run_sql(
            app,
            "SELECT * FROM CompletedCourses WHERE student_id = %s ORDER BY completed_course_id",
            (EYAD_STUDENT_ID,)
        )

    before = records()

    login(client, EYAD_EMAIL)
    submit(client, ALL_A)
    submit(client, {"grade_4": "F"})

    assert records() == before
    assert not any(row["course_id"] in (4, 9, 12) for row in records())


def test_partial_grades_count_only_entered_courses(client):

    login(client, EYAD_EMAIL)

    page = page_text(submit(client, {"grade_4": "C", "grade_9": "", "grade_12": ""}))

    # 51.9 + 6.0 quality points over 18 hours = 3.22
    assert stat(page, "projected-cgpa") == "3.22"


def test_invalid_grade_is_rejected(client):

    login(client, EYAD_EMAIL)

    page = page_text(submit(client, {"grade_4": "Z"}))

    assert '"Z" is not a grade in the active grading scale (CSAI203).' in page
    assert stat(page, "projected-cgpa") is None


def test_empty_submission_is_rejected(client):

    login(client, EYAD_EMAIL)

    page = page_text(submit(client, {}))

    assert "Enter at least one hypothetical grade" in page
    assert stat(page, "projected-cgpa") is None


def test_other_students_plan_returns_404(client):

    login(client, EYAD_EMAIL)

    assert client.get(f"{CALCULATOR_URL}?plan_id={MOHAB_MAIN_PLAN_ID}").status_code == 404

    token = get_csrf_token(client.get(f"{CALCULATOR_URL}?plan_id={EYAD_PLAN_ID}"))

    response = client.post(
        CALCULATOR_URL,
        data={"plan_id": str(MOHAB_MAIN_PLAN_ID), "csrf_token": token, **ALL_A}
    )

    assert response.status_code == 404


def test_post_without_csrf_token_is_rejected(client):

    login(client, EYAD_EMAIL)

    response = client.post(
        CALCULATOR_URL, data={"plan_id": str(EYAD_PLAN_ID), **ALL_A}
    )

    assert response.status_code == 400


def test_post_without_plan_asks_for_a_plan(client):

    login(client, EYAD_EMAIL)

    token = get_csrf_token(client.get(f"{CALCULATOR_URL}?plan_id={EYAD_PLAN_ID}"))

    page = page_text(client.post(CALCULATOR_URL, data={"csrf_token": token}))

    assert "Please select one of your semester plans." in page


def test_calculator_requires_student_login(client):

    response = client.get(CALCULATOR_URL)

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]

    login(client, ADMIN_EMAIL)

    assert client.get(CALCULATOR_URL).status_code == 403
