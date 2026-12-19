"""FR-25: Flask test-client integration tests for semester plan comparison."""

import pytest

from requirements_evolution_support import (
    ADMIN_EMAIL,
    EYAD_PLAN_ID,
    MOHAB_ALTERNATIVE_PLAN_ID,
    MOHAB_EMAIL,
    MOHAB_MAIN_PLAN_ID,
    login,
    page_text,
    restore_planning_data,
    run_sql,
    snapshot_planning_data
)


COMPARE_URL = "/student/semester-plans/compare"
LIST_URL = "/student/semester-plans"


def compare_url(first, second):

    return f"{COMPARE_URL}?first={first}&second={second}"


@pytest.fixture(autouse=True)
def restore_data(app):

    snapshot = snapshot_planning_data(app)
    yield
    restore_planning_data(app, snapshot)


def test_student_compares_two_own_plans(client):

    login(client, MOHAB_EMAIL)

    response = client.get(compare_url(MOHAB_MAIN_PLAN_ID, MOHAB_ALTERNATIVE_PLAN_ID))

    assert response.status_code == 200

    page = page_text(response)

    assert "Fall 2026 - Main Plan" in page
    assert "Fall 2026 - Alternative Plan" in page
    # Seed: main = CSAI203-01, MATH303-01, DSAI301-01; alternative =
    # CSAI203-02, CSAI204-02, MATH303-02. Each plan has 9 credit hours.
    assert 'id="first-credit-hours">9<' in page
    assert 'id="second-credit-hours">9<' in page
    assert "+0" in page
    assert "Only in first" in page          # DSAI301
    assert "Only in second" in page         # CSAI204
    assert page.count("Different section") >= 2   # CSAI203, MATH303
    assert "CSAI203: Section 01 in the first plan, Section 02" in " ".join(page.split())


def test_comparison_shows_availability_and_conflicts(app, client):

    # Section 8 (DSAI301-02, Mon/Wed 11:30-13:00) overlaps section 2
    # (CSAI203-02, Mon/Wed 11:00-12:30) in the alternative plan.
    run_sql(
        app,
        "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, 8)",
        (MOHAB_ALTERNATIVE_PLAN_ID,)
    )
    run_sql(app, "UPDATE Sections SET available_seats = 0 WHERE section_id = 4")

    login(client, MOHAB_EMAIL)

    page = page_text(client.get(compare_url(MOHAB_MAIN_PLAN_ID, MOHAB_ALTERNATIVE_PLAN_ID)))

    assert "Conflict-free" in page
    assert "conflict(s)" in page
    assert "overlap on Monday" in page
    assert "The section has no available seats." in page
    assert "seats available" in page
    assert 'id="second-credit-hours">12<' in page


def test_other_students_plan_cannot_be_compared(client):

    login(client, MOHAB_EMAIL)

    assert client.get(compare_url(MOHAB_MAIN_PLAN_ID, EYAD_PLAN_ID)).status_code == 404
    assert client.get(compare_url(EYAD_PLAN_ID, MOHAB_MAIN_PLAN_ID)).status_code == 404
    assert client.get(compare_url(MOHAB_MAIN_PLAN_ID, 999999)).status_code == 404


@pytest.mark.parametrize("query, message", [
    ("", "Please select two semester plans to compare."),
    ("?first=1", "Please select two semester plans to compare."),
    ("?first=abc&second=2", "Please select two semester plans to compare."),
    ("?first=1&second=1", "Please select two different semester plans."),
])
def test_invalid_comparison_input_is_rejected(client, query, message):

    login(client, MOHAB_EMAIL)

    response = client.get(COMPARE_URL + query)

    assert response.status_code == 302
    assert response.headers["Location"].endswith(LIST_URL)
    assert message in page_text(client.get(LIST_URL))


def test_comparison_requires_student_login(client):

    response = client.get(compare_url(1, 2))

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]

    login(client, ADMIN_EMAIL)

    assert client.get(compare_url(1, 2)).status_code == 403


def test_comparison_does_not_change_any_plan(app, client):

    before = run_sql(app, "SELECT * FROM PlannedSections ORDER BY plan_id, section_id")
    plans_before = run_sql(app, "SELECT * FROM SemesterPlans ORDER BY plan_id")

    login(client, MOHAB_EMAIL)
    client.get(compare_url(MOHAB_MAIN_PLAN_ID, MOHAB_ALTERNATIVE_PLAN_ID))

    assert run_sql(app, "SELECT * FROM PlannedSections ORDER BY plan_id, section_id") == before
    assert run_sql(app, "SELECT * FROM SemesterPlans ORDER BY plan_id") == plans_before


def test_plans_page_offers_the_comparison_form(client):

    login(client, MOHAB_EMAIL)

    page = client.get(LIST_URL).get_data(as_text=True)

    assert f'action="{COMPARE_URL}"' in page
    assert 'name="first"' in page and 'name="second"' in page
