"""Shared helpers for the Bonus Part 2 (FR-23 to FR-27) integration tests.

This module is not collected by pytest (its name does not start with
test_). It follows the helper style of test_semester_plan_integration.py.
"""

import re

from src.app.database import get_db


DEMO_PASSWORD = "Planner123!"

MOHAB_EMAIL = "mohab@example.com"
EYAD_EMAIL = "eyad@example.com"
ADMIN_EMAIL = "seif@example.com"

# Seed data: Mohab is student 1 (plans 1 and 2), Eyad is student 2 (plan 3).
MOHAB_STUDENT_ID = 1
EYAD_STUDENT_ID = 2
MOHAB_MAIN_PLAN_ID = 1
MOHAB_ALTERNATIVE_PLAN_ID = 2
EYAD_PLAN_ID = 3


def get_csrf_token(response):

    assert response.status_code == 200

    match = re.search(
        rb'name="csrf_token"\s+value="([^"]+)"',
        response.data
    )

    assert match is not None

    return match.group(1).decode()


def login(client, email):

    token = get_csrf_token(client.get("/auth/login"))

    response = client.post(
        "/auth/login",
        data={
            "email": email,
            "password": DEMO_PASSWORD,
            "csrf_token": token
        }
    )

    assert response.status_code == 302


def page_text(response):

    return (
        response.get_data(as_text=True)
        .replace("&#34;", '"')
        .replace("&#39;", "'")
        .replace("&amp;", "&")
    )


def run_sql(app, query, params=()):

    with app.app_context():

        db = get_db()
        cursor = db.cursor(dictionary=True)

        try:
            cursor.execute(query, params)

            if cursor.with_rows:
                return cursor.fetchall()

            db.commit()
            return cursor.lastrowid

        finally:
            cursor.close()


def snapshot_planning_data(app):

    return {
        "plans": run_sql(
            app,
            "SELECT plan_id, plan_name, is_preferred, updated_at "
            "FROM SemesterPlans ORDER BY plan_id"
        ),
        "pairs": run_sql(
            app,
            "SELECT plan_id, section_id FROM PlannedSections "
            "ORDER BY plan_id, section_id"
        ),
        "sections": run_sql(
            app,
            "SELECT section_id, is_active, available_seats FROM Sections"
        ),
        "records": run_sql(
            app,
            "SELECT completed_course_id FROM CompletedCourses"
        ),
        "courses": run_sql(app, "SELECT course_id FROM Courses"),
    }


def restore_planning_data(app, snapshot):
    """Remove rows a test added and restore values it changed."""

    plan_ids = {row["plan_id"] for row in snapshot["plans"]}
    pair_set = {(row["plan_id"], row["section_id"]) for row in snapshot["pairs"]}
    section_ids = {row["section_id"] for row in snapshot["sections"]}
    record_ids = {row["completed_course_id"] for row in snapshot["records"]}
    course_ids = {row["course_id"] for row in snapshot["courses"]}

    for row in run_sql(app, "SELECT plan_id, section_id FROM PlannedSections"):
        if (row["plan_id"], row["section_id"]) not in pair_set:
            run_sql(
                app,
                "DELETE FROM PlannedSections WHERE plan_id = %s AND section_id = %s",
                (row["plan_id"], row["section_id"])
            )

    current_pairs = {
        (row["plan_id"], row["section_id"])
        for row in run_sql(app, "SELECT plan_id, section_id FROM PlannedSections")
    }

    for pair in pair_set - current_pairs:
        run_sql(
            app,
            "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, %s)",
            pair
        )

    for row in run_sql(app, "SELECT plan_id FROM SemesterPlans"):
        if row["plan_id"] not in plan_ids:
            run_sql(app, "DELETE FROM SemesterPlans WHERE plan_id = %s", (row["plan_id"],))

    for row in snapshot["plans"]:
        run_sql(
            app,
            "UPDATE SemesterPlans SET plan_name = %s, is_preferred = %s, "
            "updated_at = %s WHERE plan_id = %s",
            (row["plan_name"], row["is_preferred"], row["updated_at"], row["plan_id"])
        )

    for row in run_sql(app, "SELECT completed_course_id FROM CompletedCourses"):
        if row["completed_course_id"] not in record_ids:
            run_sql(
                app,
                "DELETE FROM CompletedCourses WHERE completed_course_id = %s",
                (row["completed_course_id"],)
            )

    for row in run_sql(app, "SELECT section_id FROM Sections"):
        if row["section_id"] not in section_ids:
            run_sql(app, "DELETE FROM MeetingTimes WHERE section_id = %s", (row["section_id"],))
            run_sql(app, "DELETE FROM Sections WHERE section_id = %s", (row["section_id"],))

    for row in snapshot["sections"]:
        run_sql(
            app,
            "UPDATE Sections SET is_active = %s, available_seats = %s WHERE section_id = %s",
            (row["is_active"], row["available_seats"], row["section_id"])
        )

    for row in run_sql(app, "SELECT course_id FROM Courses"):
        if row["course_id"] not in course_ids:
            run_sql(app, "DELETE FROM Courses WHERE course_id = %s", (row["course_id"],))


def plan_rows(app, student_id):

    return run_sql(
        app,
        "SELECT * FROM SemesterPlans WHERE student_id = %s ORDER BY plan_id",
        (student_id,)
    )


def planned_section_ids(app, plan_id):

    return {
        row["section_id"]
        for row in run_sql(
            app,
            "SELECT section_id FROM PlannedSections WHERE plan_id = %s",
            (plan_id,)
        )
    }


class EligiblePrerequisiteService:
    """Stands in for PrerequisiteService where a test is not about FR-07."""

    result = {"status": "eligible", "unmet": [], "reasons": []}

    def check_eligibility(self, student_id, course_id):
        return self.result
