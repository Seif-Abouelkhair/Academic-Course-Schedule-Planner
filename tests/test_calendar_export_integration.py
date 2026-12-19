"""FR-24: Flask test-client integration tests for the iCalendar export."""

import pytest

from requirements_evolution_support import (
    ADMIN_EMAIL,
    EYAD_EMAIL,
    EYAD_PLAN_ID,
    EYAD_STUDENT_ID,
    MOHAB_MAIN_PLAN_ID,
    login,
    page_text,
    restore_planning_data,
    run_sql,
    snapshot_planning_data
)


def calendar_url(plan_id):

    return f"/student/exports/semester-plans/{plan_id}/calendar.ics"


@pytest.fixture(autouse=True)
def restore_data(app):

    snapshot = snapshot_planning_data(app)
    yield
    restore_planning_data(app, snapshot)


def unfold(text):

    return text.replace("\r\n ", "")


def test_student_downloads_own_timetable_as_ics(client):

    login(client, EYAD_EMAIL)

    response = client.get(calendar_url(EYAD_PLAN_ID))

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/calendar; charset=utf-8"
    assert response.headers["Content-Disposition"] == (
        'attachment; filename="Fall_2026_-_Main_Plan.ics"'
    )

    text = unfold(response.get_data(as_text=True))

    assert text.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n")
    assert text.endswith("END:VCALENDAR\r\n")
    # Seed plan 3: CSAI203 (Sun, Tue), MATH303 (Sun, Tue), DSAI302 (Thu).
    assert text.count("BEGIN:VEVENT") == 5


def test_events_use_seeded_meeting_times_and_term_dates(client):

    login(client, EYAD_EMAIL)

    text = unfold(client.get(calendar_url(EYAD_PLAN_ID)).get_data(as_text=True))

    # Fall 2026 starts Sunday 2026-09-20 and ends 2027-01-15.
    assert "DTSTART;TZID=Africa/Cairo:20260920T090000" in text   # CSAI203 Sunday
    assert "DTSTART;TZID=Africa/Cairo:20260922T120000" in text   # MATH303 Tuesday
    assert "DTSTART;TZID=Africa/Cairo:20260924T090000" in text   # DSAI302 Thursday
    assert "DTEND;TZID=Africa/Cairo:20260924T120000" in text
    assert text.count("RRULE:FREQ=WEEKLY;UNTIL=20270115T215959Z") == 5
    assert "LOCATION:Lab 301" in text
    assert "SUMMARY:DSAI302 Data Visualization (Section 01)" in text


def test_other_students_plan_returns_404(client):

    login(client, EYAD_EMAIL)

    assert client.get(calendar_url(MOHAB_MAIN_PLAN_ID)).status_code == 404
    assert client.get(calendar_url(999999)).status_code == 404


def test_calendar_export_requires_student_login(client):

    response = client.get(calendar_url(EYAD_PLAN_ID))

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]

    login(client, ADMIN_EMAIL)

    assert client.get(calendar_url(EYAD_PLAN_ID)).status_code == 403


def test_plan_without_meeting_times_is_not_exported(app, client):

    section_id = run_sql(
        app,
        "INSERT INTO Sections (course_id, term_id, section_number, instructor, "
        "capacity, available_seats, is_active) VALUES (4, 3, 'T9', 'TBA', 30, 10, 1)"
    )

    plan_id = run_sql(
        app,
        "INSERT INTO SemesterPlans (student_id, term_id, plan_name) "
        "VALUES (%s, 3, 'FR-24 no meetings')",
        (EYAD_STUDENT_ID,)
    )

    run_sql(
        app,
        "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, %s)",
        (plan_id, section_id)
    )

    login(client, EYAD_EMAIL)

    response = client.get(calendar_url(plan_id))

    assert response.status_code == 302
    assert f"/student/semester-plans/{plan_id}" in response.headers["Location"]

    page = page_text(client.get(response.headers["Location"]))

    assert "no verified meeting times to export" in page
    assert "CSAI203 - Section T9" in page


def test_section_without_meetings_is_left_out_of_a_mixed_plan(app, client):

    section_id = run_sql(
        app,
        "INSERT INTO Sections (course_id, term_id, section_number, instructor, "
        "capacity, available_seats, is_active) VALUES (5, 3, 'T8', 'TBA', 30, 10, 1)"
    )

    run_sql(
        app,
        "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, %s)",
        (EYAD_PLAN_ID, section_id)
    )

    login(client, EYAD_EMAIL)

    text = unfold(client.get(calendar_url(EYAD_PLAN_ID)).get_data(as_text=True))

    assert text.count("BEGIN:VEVENT") == 5
    assert "CSAI204" not in text.split("BEGIN:VEVENT", 1)[1]
    assert "X-WR-CALDESC:Not exported because meeting times are missing" in text


def test_plan_page_links_to_the_calendar_export(client):

    login(client, EYAD_EMAIL)

    page = client.get(f"/student/semester-plans/{EYAD_PLAN_ID}").get_data(as_text=True)

    assert calendar_url(EYAD_PLAN_ID) in page
