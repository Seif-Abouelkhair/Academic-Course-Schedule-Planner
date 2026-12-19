"""FR-23: Flask test-client integration tests for the academic record CSV."""

import csv
import io

import pytest

from requirements_evolution_support import (
    ADMIN_EMAIL,
    EYAD_EMAIL,
    EYAD_STUDENT_ID,
    MOHAB_EMAIL,
    login,
    restore_planning_data,
    run_sql,
    snapshot_planning_data
)


EXPORT_URL = "/student/exports/academic-record.csv"


@pytest.fixture(autouse=True)
def restore_data(app):

    snapshot = snapshot_planning_data(app)
    yield
    restore_planning_data(app, snapshot)


def csv_rows(response):

    text = response.get_data(as_text=True)

    assert text.startswith("\ufeff")

    return list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))


def test_student_downloads_own_record_as_csv(client):

    login(client, EYAD_EMAIL)

    response = client.get(EXPORT_URL)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "text/csv; charset=utf-8"
    assert response.headers["Content-Disposition"] == (
        'attachment; filename="academic_record_20240002.csv"'
    )
    assert "no-store" in response.headers["Cache-Control"]

    rows = csv_rows(response)

    assert rows[0] == [
        "Course Code", "Course Title", "Term", "Term Start Date",
        "Credit Hours", "Earned Credits", "Grade",
    ]
    assert rows[1:] == [
        ["CSAI101", "Introduction to Programming", "Fall 2025", "2025-09-21", "3", "3", "B+"],
        ["MATH101", "Calculus I", "Fall 2025", "2025-09-21", "3", "3", "A"],
        ["MATH102", "Linear Algebra", "Fall 2025", "2025-09-21", "3", "3", "B"],
        ["CSAI102", "Object-Oriented Programming", "Spring 2026", "2026-02-08", "3", "3", "B+"],
        ["MATH201", "Probability and Statistics", "Spring 2026", "2026-02-08", "3", "3", "A-"],
    ]


def test_export_contains_only_the_logged_in_students_records(client):

    login(client, MOHAB_EMAIL)

    codes = [row[0] for row in csv_rows(client.get(EXPORT_URL))[1:]]

    # CSAI201 is Mohab's only; Eyad never recorded it.
    assert "CSAI201" in codes
    assert len(codes) == 6


def test_student_id_in_query_string_is_ignored(client):

    login(client, EYAD_EMAIL)

    rows = csv_rows(client.get(EXPORT_URL + "?student_id=1"))

    assert "CSAI201" not in [row[0] for row in rows]
    assert len(rows) == 6


def test_export_requires_login(client):

    response = client.get(EXPORT_URL)

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_admin_cannot_download_student_record(client):

    login(client, ADMIN_EMAIL)

    assert client.get(EXPORT_URL).status_code == 403


def test_formula_in_stored_course_data_is_neutralized(app, client):

    course_id = run_sql(
        app,
        "INSERT INTO Courses (course_code, course_title, description, "
        "department, credit_hours, is_active) VALUES (%s, %s, %s, %s, %s, %s)",
        ("ZZ999", "=HYPERLINK(\"http://evil.test\",\"Open\")", "test", "TEST", 3, False)
    )

    run_sql(
        app,
        "INSERT INTO CompletedCourses (student_id, course_id, term_id, grade, earned_credits) "
        "VALUES (%s, %s, %s, %s, %s)",
        (EYAD_STUDENT_ID, course_id, 2, "A", 3)
    )

    login(client, EYAD_EMAIL)

    rows = csv_rows(client.get(EXPORT_URL))

    injected = next(row for row in rows if row[0] == "ZZ999")

    assert injected[1] == "'=HYPERLINK(\"http://evil.test\",\"Open\")"
    assert not any(
        cell.startswith(("=", "+", "-", "@")) for row in rows[1:] for cell in row
    )


def test_completed_courses_page_links_to_the_export(client):

    login(client, EYAD_EMAIL)

    page = client.get("/student/completed-courses").get_data(as_text=True)

    assert EXPORT_URL in page
