import re
from uuid import uuid4

import pytest

from src.app.database import get_db
from src.app.services.admin_report_service import AdminReportService


BASE = "/admin/reports"


def execute(app, sql, params=(), write=False):
    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            if write:
                db.commit()
                return cursor.lastrowid
            return cursor.fetchall()
        finally:
            cursor.close()


def login(client, email):
    token = re.search(rb'name="csrf_token"\s+value="([^"]+)"',
                      client.get("/auth/login").data).group(1).decode()
    assert client.post("/auth/login", data={
        "email": email, "password": "Planner123!", "csrf_token": token,
    }).status_code == 302


@pytest.fixture
def report_data(app):
    """Isolate report tests from the shared seed data and clean up in FK order."""
    suffix = uuid4().hex[:10]
    code = "RPT" + suffix
    term_id = course_id = None
    try:
        term_id = execute(app, """INSERT INTO AcademicTerms
            (term_name,start_date,end_date) VALUES (%s,'2099-01-01','2099-05-01')""",
            ("Report test " + suffix,), True)
        course_id = execute(app, """INSERT INTO Courses
            (course_code,course_title,department,credit_hours)
            VALUES (%s,'Report test course','CSAI',3)""", (code,), True)
        sections = []
        for number, capacity, seats, active in (
            ("R1", 20, 0, True), ("R2", 30, None, False), ("R3", 8, 8, True),
        ):
            sections.append(execute(app, """INSERT INTO Sections
                (course_id,term_id,section_number,capacity,available_seats,is_active)
                VALUES (%s,%s,%s,%s,%s,%s)""",
                (course_id, term_id, number, capacity, seats, active), True))
        plans = []
        for student, name in ((1, "Report A"), (1, "Report B"), (2, "Report C"), (2, "Empty plan")):
            plans.append(execute(app, """INSERT INTO SemesterPlans
                (student_id,term_id,plan_name) VALUES (%s,%s,%s)""",
                (student, term_id, name), True))
        # Two sections of one course in a plan must not double-count course demand.
        # The same student saves two plans; neither represents enrollment.
        for plan, section in ((plans[0], sections[0]), (plans[0], sections[1]),
                              (plans[1], sections[0]), (plans[2], sections[1])):
            execute(app, "INSERT INTO PlannedSections (plan_id,section_id) VALUES (%s,%s)",
                    (plan, section), True)
        yield {"term_id": term_id, "course_code": code, "section_ids": sections}
    finally:
        if term_id is not None:
            execute(app, "DELETE FROM SemesterPlans WHERE term_id=%s", (term_id,), True)
            execute(app, "DELETE FROM Sections WHERE term_id=%s", (term_id,), True)
        if course_id is not None:
            execute(app, "DELETE FROM Courses WHERE course_id=%s", (course_id,), True)
        if term_id is not None:
            execute(app, "DELETE FROM AcademicTerms WHERE term_id=%s", (term_id,), True)


def test_report_capacity_summary_and_html(app, client, report_data):
    term = str(report_data["term_id"])
    with app.app_context():
        report = AdminReportService().generate("offerings", term)
    assert len(report["course_rows"]) == 1
    row = report["course_rows"][0]
    assert row["course_code"] == report_data["course_code"]
    assert row["capacity"] == 58
    assert row["section_count"] == 3
    assert row["active_section_count"] == 2
    assert row["known_available_seats"] == 8
    assert row["unknown_seat_sections"] == 1
    assert len(report["section_rows"]) == 3
    login(client, "seif@example.com")
    response = client.get(BASE + "?report=offerings&term_id=" + term)
    assert response.status_code == 200
    assert report_data["course_code"].encode() in response.data
    assert b"Unknown" in response.data
    assert b">58<" in response.data
    assert b"Inactive" in response.data


def test_demand_counts_saved_plans_once_and_distinct_students(app, client, report_data):
    term = str(report_data["term_id"])
    with app.app_context():
        report = AdminReportService().generate("demand", term)
    assert len(report["course_rows"]) == 1
    assert report["course_rows"][0]["plan_count"] == 3
    assert report["course_rows"][0]["student_count"] == 2
    rows = {row["section_number"]: row for row in report["section_rows"]}
    assert set(rows) == {"R1", "R2"}
    assert (rows["R1"]["plan_count"], rows["R1"]["student_count"]) == (2, 1)
    assert (rows["R2"]["plan_count"], rows["R2"]["student_count"]) == (2, 2)
    assert not rows["R2"]["is_active"]
    login(client, "seif@example.com")
    response = client.get(BASE + "?report=demand&term_id=" + term)
    assert response.status_code == 200
    assert b"Demand by Course" in response.data
    assert b"Demand by Section" in response.data
    assert b"does not represent reservations or actual enrollments" in response.data
    assert report_data["course_code"].encode() in response.data


def test_report_authorization_and_invalid_filters(client):
    for report in ("offerings", "demand"):
        assert client.get(BASE + "?report=" + report).status_code == 302
    login(client, "mohab@example.com")
    for report in ("offerings", "demand"):
        assert client.get(BASE + "?report=" + report).status_code == 403
    login(client, "seif@example.com")
    assert client.get("/admin/dashboard").status_code == 200
    assert b"Administrative Reports" in client.get("/admin/dashboard").data
    assert client.get(BASE).status_code == 200
    assert client.get(BASE + "?report=demand").status_code == 200
    result = client.get(BASE + "?report=invalid")
    assert result.status_code == 400
    assert b"Select a valid report type" in result.data
    result = client.get(BASE + "?term_id=1%20OR%201=1")
    assert result.status_code == 400
    assert b"Select a valid academic term" in result.data


def test_empty_report_term_shows_informative_messages(app, client):
    term = execute(app, """INSERT INTO AcademicTerms
        (term_name,start_date,end_date) VALUES (%s,'2099-06-01','2099-10-01')""",
        ("Empty report " + uuid4().hex[:10],), True)
    try:
        login(client, "seif@example.com")
        for report, message in (
            ("offerings", b"No course or section report data was found"),
            ("demand", b"No planning-demand data is available"),
        ):
            response = client.get(BASE + f"?report={report}&term_id={term}")
            assert response.status_code == 200
            assert message in response.data
    finally:
        execute(app, "DELETE FROM AcademicTerms WHERE term_id=%s", (term,), True)
