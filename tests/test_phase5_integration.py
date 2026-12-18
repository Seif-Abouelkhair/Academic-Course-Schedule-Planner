# FR-13, FR-14, FR-15, FR-21 and FR-22 with the real test database

import re

import pytest

from src.app.repositories.semester_plan_repository import (
    SemesterPlanRepository
)

# Shared helpers and fixtures. restore_planner_data and planning_date are
# automatic: they undo planning changes and fix the current date.
from tests.test_semester_plan_integration import (  # noqa: F401
    ADMIN_EMAIL,
    BASE_URL,
    EYAD_EMAIL,
    EYAD_PLAN_ID,
    MOHAB_EMAIL,
    MOHAB_PLAN_ID,
    eyad_client,
    login,
    page_text,
    planned_section_ids,
    planning_date,
    post,
    prerequisites,
    restore_planner_data,
    run_sql
)


PLAN_URL = f"{BASE_URL}/{EYAD_PLAN_ID}"
DASHBOARD_URL = "/student/dashboard"
GRADUATION_URL = "/student/graduation-progress"


@pytest.fixture(autouse=True)
def restore_phase5_data(app):
    """Restore the data this file changes beyond the shared fixture."""

    sections = run_sql(app, "SELECT section_id, capacity FROM Sections")
    meetings = run_sql(
        app, "SELECT meeting_id, start_time, end_time FROM MeetingTimes"
    )

    yield

    for row in sections:
        run_sql(
            app,
            "UPDATE Sections SET capacity = %s WHERE section_id = %s",
            (row["capacity"], row["section_id"])
        )

    for row in meetings:
        run_sql(
            app,
            "UPDATE MeetingTimes SET start_time = %s, end_time = %s "
            "WHERE meeting_id = %s",
            (row["start_time"], row["end_time"], row["meeting_id"])
        )

    run_sql(app, "UPDATE Courses SET is_active = 1")

    run_sql(
        app, "DELETE FROM CompletedCourses WHERE completed_course_id > 11"
    )


def save(client):

    return post(client, f"{PLAN_URL}/save")


def logout(client):

    post(client, "/auth/logout")


def plain_text(response):

    text = re.sub(r"<[^>]+>", " ", page_text(response))

    return " ".join(text.split())


# ----------------------------------------------------------------------
# FR-13: Timetable
# ----------------------------------------------------------------------

def test_timetable_shows_time_grid_and_distinct_colors(eyad_client):

    html = page_text(eyad_client.get(f"{PLAN_URL}/timetable"))

    assert "timetable-hours" in html
    assert "09:00" in html

    colors = dict(
        (code, color) for color, code in re.findall(
            r'planner-session color-(\d).*?<strong>(\w+)</strong>',
            html,
            flags=re.S
        )
    )

    assert set(colors) == {"CSAI203", "MATH303", "DSAI302"}
    assert len(set(colors.values())) == 3


def test_empty_plan_has_no_grid(eyad_client, app):

    run_sql(
        app,
        "DELETE FROM PlannedSections WHERE plan_id = %s",
        (EYAD_PLAN_ID,)
    )

    html = page_text(eyad_client.get(f"{PLAN_URL}/timetable"))

    assert "This plan has no sections yet." in html
    assert 'class="timetable-grid"' not in html


# ----------------------------------------------------------------------
# FR-14: Alternative sections
# ----------------------------------------------------------------------

def test_refused_section_shows_alternative_that_can_be_added(
    eyad_client, app
):

    # CSAI204 Section 01 overlaps CSAI203; Section 02 does not.
    response = post(
        eyad_client, f"{PLAN_URL}/sections/add", {"section_id": "3"}
    )

    text = plain_text(response)

    assert "Schedule conflict" in text
    assert "Suggested Alternatives" in text
    assert "Add Section 02" in text
    assert "Room 202" in text
    assert "21 / 35" in text
    assert 3 not in planned_section_ids(app, EYAD_PLAN_ID)

    post(eyad_client, f"{PLAN_URL}/sections/add", {"section_id": "4"})

    assert 4 in planned_section_ids(app, EYAD_PLAN_ID)


def test_full_section_shows_alternative(eyad_client, app):

    run_sql(app, "UPDATE Sections SET available_seats = 0 WHERE section_id=4")

    text = plain_text(post(
        eyad_client, f"{PLAN_URL}/sections/add", {"section_id": "4"}
    ))

    # The only other section conflicts, so none is suggested.
    assert "has no available seats" in text
    assert "No conflict-free alternative section was found" in text
    assert "Add Section 01" not in text


def test_inactive_saved_section_can_be_switched(eyad_client, app):

    run_sql(app, "UPDATE Sections SET is_active = 0 WHERE section_id = 1")

    text = plain_text(eyad_client.get(PLAN_URL))

    assert "Alternative Sections" in text
    assert "Switch to Section 02" in text

    post(
        eyad_client,
        f"{PLAN_URL}/sections/1/replace",
        {"new_section_id": "2"}
    )

    assert planned_section_ids(app, EYAD_PLAN_ID) == {2, 5, 11}


def test_saved_section_without_alternatives_shows_message(eyad_client, app):

    run_sql(app, "UPDATE Sections SET is_active = 0 WHERE section_id = 11")

    assert (
        "No conflict-free alternative section was found for DSAI302"
        in plain_text(eyad_client.get(PLAN_URL))
    )


def test_healthy_plan_shows_no_suggestions(eyad_client):

    text = plain_text(eyad_client.get(PLAN_URL))

    assert "Alternative Sections" not in text
    assert "Review Your Plan" not in text


@pytest.mark.parametrize("value", ["abc", "-1", "999999", "1", ""])
def test_invalid_requested_section_is_ignored(eyad_client, value):

    response = eyad_client.get(f"{PLAN_URL}?requested={value}")

    assert response.status_code == 200
    assert "Suggested Alternatives" not in page_text(response)


def test_conflicting_replacement_is_labelled(eyad_client, app):

    # Sections 2 and 8 overlap on Monday.
    run_sql(
        app,
        "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, 8)",
        (EYAD_PLAN_ID,)
    )

    assert "(Conflicts)" in plain_text(eyad_client.get(PLAN_URL))


# ----------------------------------------------------------------------
# FR-15: Save and reopen
# ----------------------------------------------------------------------

def test_plan_survives_logout_and_login(eyad_client, app):

    post(eyad_client, f"{PLAN_URL}/sections/add", {"section_id": "12"})

    assert "was saved" in plain_text(save(eyad_client))

    logout(eyad_client)
    login(eyad_client, EYAD_EMAIL)

    text = plain_text(eyad_client.get(PLAN_URL))

    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5, 11, 12}
    assert "CSAI201" in text
    assert "Fall 2026" in text


def test_saving_records_the_last_updated_time(eyad_client, app):

    run_sql(
        app,
        "UPDATE SemesterPlans SET updated_at = '2026-10-01 08:00:00' "
        "WHERE plan_id = %s",
        (EYAD_PLAN_ID,)
    )

    save(eyad_client)

    row, = run_sql(
        app,
        "SELECT updated_at FROM SemesterPlans WHERE plan_id = %s",
        (EYAD_PLAN_ID,)
    )

    assert row["updated_at"].isoformat() > "2026-10-01T08:00:00"


@pytest.mark.parametrize("change, expected", [
    (
        "UPDATE Sections SET available_seats = 2 WHERE section_id = 1",
        "Available seats changed from 24 to 2."
    ),
    (
        "UPDATE Sections SET capacity = 50 WHERE section_id = 1",
        "Total capacity changed from 40 to 50."
    ),
    (
        "UPDATE MeetingTimes SET start_time = '08:30:00' "
        "WHERE section_id = 1 AND day_of_week = 'Sunday'",
        "to Sunday 08:30-10:30 (Room 101)"
    )
])
def test_changes_are_reported_until_the_plan_is_saved(
    eyad_client, app, change, expected
):

    save(eyad_client)

    assert "Review Your Plan" not in plain_text(eyad_client.get(PLAN_URL))

    run_sql(app, change)

    assert expected in plain_text(eyad_client.get(PLAN_URL))
    assert expected in plain_text(eyad_client.get(f"{PLAN_URL}/timetable"))

    assert expected not in plain_text(save(eyad_client))


def test_unavailable_section_stays_flagged_after_saving(eyad_client, app):

    run_sql(app, "UPDATE Courses SET is_active = 0 WHERE course_id = 4")

    response = save(eyad_client)
    html = page_text(response)

    assert "still needs your attention" in html
    assert "Review Your Plan" in html

    row = next(
        row for row in re.findall(
            r"<tr.*?</tr>", html.split("Planned Sections")[1], flags=re.S
        )
        if "CSAI203" in row
    )

    assert "planner-badge inactive" in row
    assert "planner-badge ok" not in row


def test_new_and_replaced_sections_start_with_current_details(
    eyad_client, app
):

    post(eyad_client, f"{PLAN_URL}/sections/add", {"section_id": "12"})
    post(
        eyad_client,
        f"{PLAN_URL}/sections/1/replace",
        {"new_section_id": "2"}
    )

    rows = run_sql(
        app,
        "SELECT section_id, reviewed_available_seats, reviewed_meetings "
        "FROM PlannedSections WHERE plan_id = %s AND section_id IN (2, 12) "
        "ORDER BY section_id",
        (EYAD_PLAN_ID,)
    )

    assert [row["reviewed_available_seats"] for row in rows] == [21, 24]
    assert rows[1]["reviewed_meetings"] == "Thursday 12:30-15:30 (Room 401)"


def test_student_cannot_save_another_students_plan(eyad_client, app):

    response = post(eyad_client, f"{BASE_URL}/{MOHAB_PLAN_ID}/save")

    assert response.status_code == 404

    # The repository protects the plan even without the controller.
    run_sql(app, "UPDATE PlannedSections SET reviewed_at = NULL")

    with app.app_context():
        SemesterPlanRepository().save_plan(MOHAB_PLAN_ID, 2)

    assert run_sql(
        app,
        "SELECT section_id FROM PlannedSections "
        "WHERE reviewed_at IS NOT NULL"
    ) == []


def test_save_requires_login_and_csrf_token(client, eyad_client):

    assert eyad_client.post(f"{PLAN_URL}/save").status_code == 400

    logout(eyad_client)

    response = post(
        eyad_client, f"{PLAN_URL}/save", token_page="/auth/login"
    )

    assert "/auth/login" in response.request.path


# ----------------------------------------------------------------------
# FR-21: Dashboard
# ----------------------------------------------------------------------

def test_dashboard_shows_recorded_figures(client):

    login(client, MOHAB_EMAIL)

    response = client.get(DASHBOARD_URL)
    text = plain_text(response)

    assert "Semester GPA 3.43 Spring 2026" in text
    assert "Cumulative GPA 3.55" in text
    assert "Completed Courses 6" in text
    assert "Remaining Credits 126 18 credit hours completed" in text
    assert "12.5%" in text
    assert text.index("Fall 2025 3.67") < text.index("Spring 2026 3.43")
    assert "Fall 2026 - Main Plan" in text
    assert b'stroke-dasharray="12.50 100"' in response.data


def test_dashboard_updates_when_records_change(client, app):

    login(client, MOHAB_EMAIL)

    post(
        client,
        "/student/completed-courses/add",
        {"course_id": "5", "term_id": "2", "grade": "A"},
        token_page="/student/completed-courses/add"
    )

    text = plain_text(client.get(DASHBOARD_URL))

    assert "Completed Courses 7" in text
    assert "Remaining Credits 123 21 credit hours completed" in text


def test_dashboard_shows_review_notice(eyad_client, app):

    run_sql(app, "UPDATE Sections SET is_active = 0 WHERE section_id = 1")

    assert "1 section(s) need your review" in plain_text(
        eyad_client.get(DASHBOARD_URL)
    )


def test_dashboard_without_records_or_plans(client, app):

    user_id = run_sql(
        app,
        "INSERT INTO Users (full_name, email, password_hash, role) "
        "SELECT 'New Student', 'phase5-new@example.com', password_hash, "
        "'student' FROM Users WHERE user_id = 3"
    )
    run_sql(
        app,
        "INSERT INTO Students (user_id, program_id, student_number) "
        "VALUES (%s, 1, 'PHASE5-NEW')",
        (user_id,)
    )

    try:

        login(client, "phase5-new@example.com")

        text = plain_text(client.get(DASHBOARD_URL))

        assert "Semester GPA N/A" in text
        assert "Cumulative GPA N/A" in text
        assert "Remaining Credits 144" in text
        assert "You have no plan" in text
        assert client.get(GRADUATION_URL).status_code == 200

    finally:

        run_sql(app, "DELETE FROM Students WHERE user_id = %s", (user_id,))
        run_sql(app, "DELETE FROM Users WHERE user_id = %s", (user_id,))


# ----------------------------------------------------------------------
# FR-22: Graduation progress
# ----------------------------------------------------------------------

def test_graduation_progress_matches_seed_records(client):

    login(client, MOHAB_EMAIL)

    text = plain_text(client.get(GRADUATION_URL))

    assert "Data Science and Artificial Intelligence" in text
    assert "18 / 144 credit hours 12.50%" in text
    assert "Mathematics Requirements In progress 9 / 24 credit hours" in text
    assert "Artificial Intelligence Core Not started 0 / 42" in text
    assert "University Requirements Course list not configured" in text
    assert "only partially available" in text
    assert "not an official graduation decision" in text


def test_graduation_progress_belongs_to_the_logged_in_student(eyad_client):

    # Eyad has not completed CSAI201; Mohab has.
    text = plain_text(eyad_client.get(f"{GRADUATION_URL}?student_id=1"))

    assert "15 / 144 credit hours" in text


def test_graduation_progress_access(client):

    response = client.get(GRADUATION_URL)

    assert response.status_code == 302
    assert "/auth/login" in response.location

    login(client, ADMIN_EMAIL)

    assert client.get(GRADUATION_URL).status_code == 403
