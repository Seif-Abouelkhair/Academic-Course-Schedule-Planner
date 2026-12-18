import re
from datetime import date

import pytest

from mysql.connector.errors import IntegrityError

from src.app.database import get_db
from src.app.repositories.semester_plan_repository import (
    SemesterPlanRepository
)
import src.app.services.semester_plan_service as semester_plan_service


BASE_URL = "/student/semester-plans"

MOHAB_EMAIL = "mohab@example.com"
EYAD_EMAIL = "eyad@example.com"
ADMIN_EMAIL = "seif@example.com"

DEMO_PASSWORD = "Planner123!"

# Seed data: Eyad (student 2) owns plan 3 with sections 1, 5 and 11.
# Mohab (student 1) owns plans 1 and 2.
EYAD_STUDENT_ID = 2
EYAD_PLAN_ID = 3
MOHAB_PLAN_ID = 1


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------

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


def post(client, url, data=None, token_page=f"{BASE_URL}/new"):

    form = dict(data or {})
    form["csrf_token"] = get_csrf_token(client.get(token_page))

    return client.post(url, data=form, follow_redirects=True)


def page_text(response):

    return response.get_data(as_text=True).replace("&#34;", '"')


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


def planned_section_ids(app, plan_id):

    rows = run_sql(
        app,
        "SELECT section_id FROM PlannedSections WHERE plan_id = %s",
        (plan_id,)
    )

    return {row["section_id"] for row in rows}


def plans_for(app, student_id):

    return run_sql(
        app,
        "SELECT * FROM SemesterPlans WHERE student_id = %s",
        (student_id,)
    )


class FakePrerequisiteService:

    result = {"status": "eligible", "unmet": [], "reasons": []}

    def check_eligibility(self, student_id, course_id):
        return self.result


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------

@pytest.fixture(autouse=True)
def restore_planner_data(app):
    """Snapshot semester planning data and restore it after each test."""

    plans = run_sql(app, "SELECT plan_id, is_preferred FROM SemesterPlans")
    pairs = run_sql(app, "SELECT plan_id, section_id FROM PlannedSections")
    sections = run_sql(
        app,
        "SELECT section_id, is_active, available_seats FROM Sections"
    )

    plan_ids = {row["plan_id"] for row in plans}
    pair_set = {(row["plan_id"], row["section_id"]) for row in pairs}
    section_ids = {row["section_id"] for row in sections}

    yield

    current_pairs = run_sql(
        app, "SELECT plan_id, section_id FROM PlannedSections"
    )

    for row in current_pairs:

        pair = (row["plan_id"], row["section_id"])

        if pair not in pair_set:
            run_sql(
                app,
                "DELETE FROM PlannedSections "
                "WHERE plan_id = %s AND section_id = %s",
                pair
            )

    for plan_id, section_id in pair_set - {
        (row["plan_id"], row["section_id"]) for row in current_pairs
    }:
        run_sql(
            app,
            "INSERT INTO PlannedSections (plan_id, section_id) "
            "VALUES (%s, %s)",
            (plan_id, section_id)
        )

    for row in run_sql(app, "SELECT plan_id FROM SemesterPlans"):

        if row["plan_id"] not in plan_ids:
            run_sql(
                app,
                "DELETE FROM SemesterPlans WHERE plan_id = %s",
                (row["plan_id"],)
            )

    for row in plans:
        run_sql(
            app,
            "UPDATE SemesterPlans SET is_preferred = %s WHERE plan_id = %s",
            (row["is_preferred"], row["plan_id"])
        )

    for row in run_sql(app, "SELECT section_id FROM Sections"):

        if row["section_id"] not in section_ids:
            run_sql(
                app,
                "DELETE FROM MeetingTimes WHERE section_id = %s",
                (row["section_id"],)
            )
            run_sql(
                app,
                "DELETE FROM Sections WHERE section_id = %s",
                (row["section_id"],)
            )

    for row in sections:
        run_sql(
            app,
            "UPDATE Sections SET is_active = %s, available_seats = %s "
            "WHERE section_id = %s",
            (row["is_active"], row["available_seats"], row["section_id"])
        )


# The seed data plans for Fall 2026. A fixed date keeps these tests
# passing after that term ends.
@pytest.fixture(autouse=True)
def planning_date(monkeypatch):

    monkeypatch.setattr(
        semester_plan_service.SemesterPlanService,
        "_today",
        staticmethod(lambda: date(2026, 12, 5))
    )


@pytest.fixture
def prerequisites(monkeypatch):

    fake = FakePrerequisiteService()
    fake.result = {"status": "eligible", "unmet": [], "reasons": []}

    monkeypatch.setattr(
        semester_plan_service,
        "load_prerequisite_service",
        lambda: fake
    )

    return fake


@pytest.fixture
def eyad_client(client, prerequisites):

    login(client, EYAD_EMAIL)

    return client


# ----------------------------------------------------------------------
# Authentication and authorization
# ----------------------------------------------------------------------

@pytest.mark.parametrize(
    "url",
    [
        BASE_URL,
        f"{BASE_URL}/new",
        f"{BASE_URL}/{EYAD_PLAN_ID}",
        f"{BASE_URL}/{EYAD_PLAN_ID}/timetable"
    ]
)
def test_guest_is_redirected_to_login(client, url):

    response = client.get(url)

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_guest_cannot_add_section(client, app):

    before = planned_section_ids(app, EYAD_PLAN_ID)

    response = client.post(
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/add",
        data={"section_id": "12"}
    )

    assert response.status_code in (302, 400)
    assert planned_section_ids(app, EYAD_PLAN_ID) == before


def test_admin_is_denied(client):

    login(client, ADMIN_EMAIL)

    assert client.get(BASE_URL).status_code == 403
    assert client.get(f"{BASE_URL}/{EYAD_PLAN_ID}").status_code == 403


def test_post_without_csrf_token_is_rejected(eyad_client, app):

    before = planned_section_ids(app, EYAD_PLAN_ID)

    response = eyad_client.post(
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/add",
        data={"section_id": "12"}
    )

    assert response.status_code == 400
    assert planned_section_ids(app, EYAD_PLAN_ID) == before


def test_student_sees_only_own_plans(eyad_client):

    text = page_text(eyad_client.get(BASE_URL))

    assert "Fall 2026 - Main Plan" in text
    assert "Fall 2026 - Alternative Plan" not in text


@pytest.mark.parametrize(
    "suffix",
    ["", "/timetable"]
)
def test_other_students_plan_pages_return_404(eyad_client, suffix):

    response = eyad_client.get(f"{BASE_URL}/{MOHAB_PLAN_ID}{suffix}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "suffix, data",
    [
        ("/sections/add", {"section_id": "12"}),
        ("/sections/1/remove", {}),
        ("/sections/1/replace", {"new_section_id": "2"}),
        ("/preferred", {})
    ]
)
def test_other_students_plan_cannot_be_modified(
    eyad_client, app, suffix, data
):

    before = planned_section_ids(app, MOHAB_PLAN_ID)

    form = dict(data)
    form["csrf_token"] = get_csrf_token(eyad_client.get(f"{BASE_URL}/new"))

    response = eyad_client.post(
        f"{BASE_URL}/{MOHAB_PLAN_ID}{suffix}",
        data=form
    )

    assert response.status_code == 404
    assert planned_section_ids(app, MOHAB_PLAN_ID) == before


# ----------------------------------------------------------------------
# FR-09: Create semester plan
# ----------------------------------------------------------------------

def test_create_plan_and_multiple_plans_for_same_term(eyad_client, app):

    first = post(
        eyad_client,
        f"{BASE_URL}/new",
        {"term_id": "3", "plan_name": "Integration Plan A"}
    )

    second = post(
        eyad_client,
        f"{BASE_URL}/new",
        {"term_id": "3", "plan_name": "Integration Plan B"}
    )

    assert "was created" in page_text(first)
    assert "was created" in page_text(second)

    names = {
        plan["plan_name"]
        for plan in plans_for(app, EYAD_STUDENT_ID)
        if plan["term_id"] == 3
    }

    assert {"Integration Plan A", "Integration Plan B"} <= names


def test_create_plan_ignores_submitted_student_id(eyad_client, app):

    post(
        eyad_client,
        f"{BASE_URL}/new",
        {
            "term_id": "4",
            "plan_name": "Spoofed Owner Plan",
            "student_id": "1"
        }
    )

    owners = run_sql(
        app,
        "SELECT student_id FROM SemesterPlans WHERE plan_name = %s",
        ("Spoofed Owner Plan",)
    )

    assert [row["student_id"] for row in owners] == [EYAD_STUDENT_ID]


def test_duplicate_plan_name_is_rejected_case_insensitively(eyad_client, app):

    before = len(plans_for(app, EYAD_STUDENT_ID))

    response = post(
        eyad_client,
        f"{BASE_URL}/new",
        {"term_id": "3", "plan_name": "fall 2026 - main plan"}
    )

    assert "already have a plan named" in page_text(response)
    assert len(plans_for(app, EYAD_STUDENT_ID)) == before


def test_same_name_allowed_for_another_student(client, app, prerequisites):

    login(client, MOHAB_EMAIL)

    response = post(
        client,
        f"{BASE_URL}/new",
        {"term_id": "4", "plan_name": "Fall 2026 - Main Plan"}
    )

    assert "was created" in page_text(response)


@pytest.mark.parametrize(
    "data, expected",
    [
        ({"term_id": "", "plan_name": "X"}, "Please select an academic term."),
        ({"term_id": "3", "plan_name": "  "}, "Please enter a plan name."),
        ({"term_id": "1", "plan_name": "Old"}, "not available for planning"),
        ({"term_id": "999", "plan_name": "X"}, "not available for planning")
    ]
)
def test_invalid_plan_input_is_rejected(eyad_client, app, data, expected):

    before = len(plans_for(app, EYAD_STUDENT_ID))

    response = post(eyad_client, f"{BASE_URL}/new", data)

    assert expected in page_text(response)
    assert len(plans_for(app, EYAD_STUDENT_ID)) == before


def test_only_one_preferred_plan_per_term(eyad_client, app):

    post(
        eyad_client,
        f"{BASE_URL}/new",
        {"term_id": "3", "plan_name": "Preferred A", "is_preferred": "1"}
    )

    preferred = [
        plan["plan_name"]
        for plan in plans_for(app, EYAD_STUDENT_ID)
        if plan["term_id"] == 3 and plan["is_preferred"]
    ]

    assert preferred == ["Preferred A"]

    post(eyad_client, f"{BASE_URL}/{EYAD_PLAN_ID}/preferred")

    preferred = [
        plan["plan_id"]
        for plan in plans_for(app, EYAD_STUDENT_ID)
        if plan["term_id"] == 3 and plan["is_preferred"]
    ]

    assert preferred == [EYAD_PLAN_ID]


# ----------------------------------------------------------------------
# FR-10: Add section
# ----------------------------------------------------------------------

def add(client, section_id, plan_id=EYAD_PLAN_ID):

    return post(
        client,
        f"{BASE_URL}/{plan_id}/sections/add",
        {"section_id": str(section_id)}
    )


def test_add_valid_section(eyad_client, app):

    response = add(eyad_client, 12)

    assert "was added" in page_text(response)
    assert "Total planned credit hours: 12" in page_text(response)
    assert 12 in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_duplicate_section_and_course_rejected(eyad_client, app):

    before = planned_section_ids(app, EYAD_PLAN_ID)

    assert "already in this plan" in page_text(add(eyad_client, 1))
    assert "Another section of CSAI203" in page_text(add(eyad_client, 2))

    assert planned_section_ids(app, EYAD_PLAN_ID) == before


def test_add_section_from_other_term_rejected(eyad_client, app):

    post(
        eyad_client,
        f"{BASE_URL}/new",
        {"term_id": "4", "plan_name": "Spring Plan"}
    )

    plan_id = next(
        plan["plan_id"]
        for plan in plans_for(app, EYAD_STUDENT_ID)
        if plan["plan_name"] == "Spring Plan"
    )

    response = add(eyad_client, 12, plan_id)

    assert "is not offered in Spring 2027" in page_text(response)
    assert planned_section_ids(app, plan_id) == set()


def test_add_inactive_section_rejected(eyad_client, app):

    run_sql(app, "UPDATE Sections SET is_active = 0 WHERE section_id = 12")

    response = add(eyad_client, 12)

    assert "is not active" in page_text(response)
    assert 12 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_full_section_rejected(eyad_client, app):

    run_sql(
        app,
        "UPDATE Sections SET available_seats = 0 WHERE section_id = 12"
    )

    response = add(eyad_client, 12)

    assert "has no available seats" in page_text(response)
    assert 12 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_section_with_unknown_seats_rejected(eyad_client, app):

    run_sql(
        app,
        "UPDATE Sections SET available_seats = NULL WHERE section_id = 12"
    )

    response = add(eyad_client, 12)

    assert "Seat availability" in page_text(response)
    assert 12 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_nonexistent_section_rejected(eyad_client):

    assert "does not exist" in page_text(add(eyad_client, 99999))


def test_add_section_with_unmet_prerequisites_rejected(
    eyad_client, app, prerequisites
):

    prerequisites.result = {
        "status": "ineligible",
        "unmet": [{"course_code": "CSAI201", "course_title": "Data Structures"}],
        "reasons": []
    }

    response = add(eyad_client, 7)

    assert "do not meet the prerequisites" in page_text(response)
    assert "CSAI201 Data Structures" in page_text(response)
    assert 7 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_section_with_unconfirmed_eligibility_rejected(
    eyad_client, app, prerequisites
):

    prerequisites.result = {
        "status": "requires_confirmation",
        "unmet": [],
        "reasons": ["Prerequisite data is incomplete."]
    }

    response = add(eyad_client, 12)

    assert "could not be confirmed" in page_text(response)
    assert 12 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_section_blocked_when_prerequisite_service_missing(
    eyad_client, app, monkeypatch
):

    monkeypatch.setattr(
        semester_plan_service,
        "load_prerequisite_service",
        lambda: None
    )

    response = add(eyad_client, 12)

    assert "could not be confirmed" in page_text(response)
    assert 12 not in planned_section_ids(app, EYAD_PLAN_ID)


def test_add_conflicting_section_rejected_with_details(eyad_client, app):

    # Section 3 (CSAI204) overlaps section 1 (CSAI203) Sun/Tue 10:00-10:30.
    response = add(eyad_client, 3)

    text = page_text(response)

    assert "Schedule conflict" in text
    assert "CSAI203 - Section 01" in text
    assert "CSAI204 - Section 01" in text
    assert "Sunday from 10:00 to 10:30" in text
    assert "Tuesday from 10:00 to 10:30" in text
    assert 3 not in planned_section_ids(app, EYAD_PLAN_ID)


# ----------------------------------------------------------------------
# FR-11: Remove and replace
# ----------------------------------------------------------------------

def test_remove_section(eyad_client, app):

    response = post(
        eyad_client,
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/11/remove"
    )

    assert "was removed" in page_text(response)
    assert "Total planned credit hours: 6" in page_text(response)
    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5}


def test_remove_section_not_in_plan(eyad_client, app):

    response = post(
        eyad_client,
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/12/remove"
    )

    assert "not in this plan" in page_text(response)
    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5, 11}


def test_replace_section_with_same_course(eyad_client, app):

    response = post(
        eyad_client,
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/1/replace",
        {"new_section_id": "2"}
    )

    assert "was replaced with Section 02" in page_text(response)
    assert "Total planned credit hours: 9" in page_text(response)
    assert planned_section_ids(app, EYAD_PLAN_ID) == {2, 5, 11}


def test_replace_with_different_course_keeps_original(eyad_client, app):

    response = post(
        eyad_client,
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/1/replace",
        {"new_section_id": "12"}
    )

    assert "must be another section of CSAI203" in page_text(response)
    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5, 11}


def test_replace_with_conflicting_section_keeps_original(eyad_client, app):

    # Section 8 (DSAI301) meets Mon/Wed 11:30-13:00.
    add(eyad_client, 8)

    assert 8 in planned_section_ids(app, EYAD_PLAN_ID)

    # Section 2 (CSAI203) meets Mon/Wed 11:00-12:30 -> conflict with 8.
    response = post(
        eyad_client,
        f"{BASE_URL}/{EYAD_PLAN_ID}/sections/1/replace",
        {"new_section_id": "2"}
    )

    text = page_text(response)

    assert "Schedule conflict" in text
    assert "Monday from 11:30 to 12:30" in text
    assert "original section CSAI203 - Section 01 was kept" in text
    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5, 8, 11}


def test_failed_replacement_transaction_rolls_back(app):

    with app.app_context():

        repository = SemesterPlanRepository()

        # Section 99999 does not exist, so the INSERT violates the
        # foreign key after the original section has been deleted.
        with pytest.raises(IntegrityError):
            repository.replace_section(
                EYAD_PLAN_ID,
                EYAD_STUDENT_ID,
                1,
                99999
            )

    assert planned_section_ids(app, EYAD_PLAN_ID) == {1, 5, 11}


def test_repository_ignores_plans_owned_by_other_students(app):

    with app.app_context():

        repository = SemesterPlanRepository()

        assert repository.find_by_id(MOHAB_PLAN_ID, EYAD_STUDENT_ID) is None
        assert repository.add_section(MOHAB_PLAN_ID, EYAD_STUDENT_ID, 12) == 0
        assert repository.remove_section(
            MOHAB_PLAN_ID, EYAD_STUDENT_ID, 1
        ) == 0
        assert repository.replace_section(
            MOHAB_PLAN_ID, EYAD_STUDENT_ID, 1, 2
        ) is False

    assert planned_section_ids(app, MOHAB_PLAN_ID) == {1, 5, 7}


# ----------------------------------------------------------------------
# FR-12: Conflict display and unverified sections
# ----------------------------------------------------------------------

def test_existing_conflict_is_displayed_in_plan_and_timetable(eyad_client, app):

    # Simulate data that became conflicting after it was saved.
    run_sql(
        app,
        "INSERT INTO PlannedSections (plan_id, section_id) VALUES (%s, %s)",
        (EYAD_PLAN_ID, 3)
    )

    details = page_text(eyad_client.get(f"{BASE_URL}/{EYAD_PLAN_ID}"))

    assert "Schedule Conflicts" in details
    assert "10:00 &ndash; 10:30" in details or "10:00 – 10:30" in details

    timetable = page_text(
        eyad_client.get(f"{BASE_URL}/{EYAD_PLAN_ID}/timetable")
    )

    assert "schedule conflict(s)" in timetable
    assert "planner-session color-" in timetable
    assert "conflict" in timetable


def test_conflict_free_plan_is_confirmed(eyad_client):

    text = page_text(eyad_client.get(f"{BASE_URL}/{EYAD_PLAN_ID}/timetable"))

    assert "Conflict-free: all meeting times were verified." in text


def test_section_without_meetings_is_unverified(eyad_client, app):

    section_id = run_sql(
        app,
        "INSERT INTO Sections (course_id, term_id, section_number, "
        "instructor, capacity, is_active, available_seats) "
        "VALUES (3, 3, '99', 'TBA', 30, 1, 10)"
    )

    response = add(eyad_client, section_id)

    assert "was added" in page_text(response)
    assert "unverified" in page_text(response)

    timetable = page_text(
        eyad_client.get(f"{BASE_URL}/{EYAD_PLAN_ID}/timetable")
    )

    assert "cannot be confirmed as conflict-free" in timetable
    assert "Conflict-free: all meeting times were verified." not in timetable
