import re
from decimal import Decimal

import pytest

from mysql.connector.errors import IntegrityError

from src.app.database import get_db
from src.app.models.completed_course import CompletedCourse
from src.app.repositories.completed_course_repository import (
    CompletedCourseRepository
)
from src.app.services.academic_record_service import (
    AcademicRecordService
)


BASE_URL = "/student/completed-courses"

MOHAB_EMAIL = "mohab@example.com"
EYAD_EMAIL = "eyad@example.com"
ADMIN_EMAIL = "seif@example.com"

DEMO_PASSWORD = "Planner123!"


# Helper functions

def get_csrf_token(response):

    assert response.status_code == 200

    token_match = re.search(
        rb'name="csrf_token"\s+value="([^"]+)"',
        response.data
    )

    assert token_match is not None

    return token_match.group(1).decode()


def login(client, email):

    response = client.get("/auth/login")

    token = get_csrf_token(response)

    response = client.post(
        "/auth/login",
        data={
            "email": email,
            "password": DEMO_PASSWORD,
            "csrf_token": token
        },
        follow_redirects=False
    )

    assert response.status_code == 302

    return response


def submit_record(client, url, data):

    response = client.get(url)

    token = get_csrf_token(response)

    form_data = data.copy()
    form_data["csrf_token"] = token

    return client.post(
        url,
        data=form_data,
        follow_redirects=True
    )


def get_records(app, student_id):

    with app.app_context():

        repository = CompletedCourseRepository()

        return repository.find_by_student_id(student_id)


def get_record(app, record_id, student_id):

    with app.app_context():

        repository = CompletedCourseRepository()

        return repository.find_by_id(
            record_id,
            student_id
        )


def get_summary(app, student_id):

    with app.app_context():

        service = AcademicRecordService()

        return service.get_academic_summary(student_id)


# Fixtures

@pytest.fixture
def student_client(client):

    login(client, MOHAB_EMAIL)

    return client


@pytest.fixture
def eyad_client(client):

    login(client, EYAD_EMAIL)

    return client


@pytest.fixture
def admin_client(client):

    login(client, ADMIN_EMAIL)

    return client


@pytest.fixture
def record_data(app):

    data = {
        "course_id": "4",
        "term_id": "3",
        "grade": "A"
    }

    # Verify the temporary record does not already exist.
    with app.app_context():

        db = get_db()
        cursor = db.cursor()

        try:

            cursor.execute("SELECT DATABASE()")

            assert cursor.fetchone()[0] == (
                "academic_planner_test"
            )

            cursor.execute(
                """
                SELECT COUNT(*)
                FROM CompletedCourses
                WHERE student_id IN (1, 2)
                    AND course_id = %s
                    AND term_id = %s
                """,
                (4, 3)
            )

            assert cursor.fetchone()[0] == 0, (
                "Temporary test records already exist."
            )

        finally:

            cursor.close()

    yield data

    # Remove only temporary records created by these tests.
    with app.app_context():

        db = get_db()
        cursor = db.cursor()

        try:

            cursor.execute("SELECT DATABASE()")

            assert cursor.fetchone()[0] == (
                "academic_planner_test"
            )

            cursor.execute(
                """
                DELETE FROM CompletedCourses
                WHERE student_id IN (1, 2)
                    AND course_id = %s
                    AND term_id = %s
                """,
                (4, 3)
            )

            db.commit()

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()


@pytest.fixture
def temporary_record(app, record_data):

    with app.app_context():

        repository = CompletedCourseRepository()

        record = CompletedCourse(
            student_id=1,
            course_id=4,
            term_id=3,
            grade="A",
            earned_credits=3
        )

        record_id = repository.create(record)

    return record_id


# Read operations

def test_completed_courses_page(student_client):

    response = student_client.get(BASE_URL)

    assert response.status_code == 200
    assert b"Completed Courses" in response.data
    assert b"Academic History" in response.data
    assert b"Cumulative GPA" in response.data
    assert b"Academic Progress" in response.data
    assert b"Semester GPA" in response.data


def test_mohab_academic_summary(app, student_client):

    summary = get_summary(app, 1)

    assert len(summary["records"]) == 6

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.55")
    )

    progress = summary["progress"]

    assert progress["completed_courses"] == 6
    assert progress["earned_credit_hours"] == 18
    assert progress["remaining_credit_hours"] == 126

    assert progress["progress_percentage"] == (
        Decimal("12.50")
    )


def test_eyad_academic_summary(app, eyad_client):

    summary = get_summary(app, 2)

    assert len(summary["records"]) == 5

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.46")
    )

    progress = summary["progress"]

    assert progress["earned_credit_hours"] == 15
    assert progress["remaining_credit_hours"] == 129

    assert progress["progress_percentage"] == (
        Decimal("10.42")
    )


def test_student_dashboard_navigation(student_client):

    response = student_client.get("/student/dashboard")

    assert response.status_code == 200
    assert b"Manage Completed Courses" in response.data
    assert BASE_URL.encode() in response.data


def test_add_completed_course_page(student_client):

    response = student_client.get(
        f"{BASE_URL}/add"
    )

    assert response.status_code == 200
    assert b"Add Completed Course" in response.data
    assert b'name="course_id"' in response.data
    assert b'name="term_id"' in response.data
    assert b'name="grade"' in response.data
    assert b"csrf_token" in response.data


def test_edit_owned_record_page(student_client):

    response = student_client.get(
        f"{BASE_URL}/1/edit"
    )

    assert response.status_code == 200
    assert b"Edit Completed Course" in response.data
    assert b"Save Changes" in response.data


# Create operations

def test_create_completed_course(
    app, student_client, record_data
):

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        record_data
    )

    assert response.status_code == 200

    assert (
        b"Completed course added successfully."
        in response.data
    )

    records = get_records(app, 1)

    assert len(records) == 7

    new_record = next(
        record for record in records
        if record["course_id"] == 4
        and record["term_id"] == 3
    )

    assert new_record["student_id"] == 1
    assert new_record["grade"] == "A"
    assert new_record["earned_credits"] == 3


def test_create_recalculates_academic_summary(
    app, student_client, record_data
):

    submit_record(
        student_client,
        f"{BASE_URL}/add",
        record_data
    )

    summary = get_summary(app, 1)

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.61")
    )

    progress = summary["progress"]

    assert progress["completed_courses"] == 7
    assert progress["earned_credit_hours"] == 21
    assert progress["remaining_credit_hours"] == 123

    assert progress["progress_percentage"] == (
        Decimal("14.58")
    )


def test_create_failed_course(
    app, student_client, record_data
):

    data = record_data.copy()
    data["grade"] = "F"

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        data
    )

    assert response.status_code == 200

    assert (
        b"Completed course added successfully."
        in response.data
    )

    summary = get_summary(app, 1)

    assert len(summary["records"]) == 7

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.04")
    )

    assert summary["progress"]["earned_credit_hours"] == 18

    new_record = next(
        record for record in summary["records"]
        if record["course_id"] == 4
        and record["term_id"] == 3
    )

    assert new_record["earned_credits"] == 0


def test_duplicate_attempt_rejected(
    app, student_client, record_data, temporary_record
):

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        record_data
    )

    assert response.status_code == 200

    assert (
        b"A record for this course and academic term already exists."
        in response.data
    )

    assert len(get_records(app, 1)) == 7


# Validation

@pytest.mark.parametrize(
    "field,value",
    [
        ("course_id", ""),
        ("course_id", "abc"),
        ("course_id", "999999"),
        ("term_id", ""),
        ("term_id", "abc"),
        ("term_id", "999999"),
        ("grade", ""),
        ("grade", "Z")
    ]
)
def test_invalid_record_rejected(
    app, student_client, record_data, field, value
):

    data = record_data.copy()
    data[field] = value

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        data
    )

    assert response.status_code == 200

    assert (
        b"Completed course added successfully."
        not in response.data
    )

    assert len(get_records(app, 1)) == 6


# Form manipulation

def test_forged_student_id_ignored(
    app, student_client, record_data
):

    data = record_data.copy()
    data["student_id"] = "2"

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        data
    )

    assert (
        b"Completed course added successfully."
        in response.data
    )

    assert len(get_records(app, 1)) == 7
    assert len(get_records(app, 2)) == 5


def test_forged_earned_credits_ignored(
    app, student_client, record_data
):

    data = record_data.copy()
    data["earned_credits"] = "999"

    response = submit_record(
        student_client,
        f"{BASE_URL}/add",
        data
    )

    assert (
        b"Completed course added successfully."
        in response.data
    )

    records = get_records(app, 1)

    new_record = next(
        record for record in records
        if record["course_id"] == 4
        and record["term_id"] == 3
    )

    assert new_record["earned_credits"] == 3


# Update operations

def test_update_completed_course(
    app, student_client, record_data, temporary_record
):

    data = record_data.copy()
    data["grade"] = "B"

    response = submit_record(
        student_client,
        f"{BASE_URL}/{temporary_record}/edit",
        data
    )

    assert response.status_code == 200

    assert (
        b"Completed course updated successfully."
        in response.data
    )

    record = get_record(app, temporary_record, 1)

    assert record["grade"] == "B"
    assert record["earned_credits"] == 3

    summary = get_summary(app, 1)

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.47")
    )


def test_update_grade_to_failed(
    app, student_client, record_data, temporary_record
):

    data = record_data.copy()
    data["grade"] = "F"

    response = submit_record(
        student_client,
        f"{BASE_URL}/{temporary_record}/edit",
        data
    )

    assert (
        b"Completed course updated successfully."
        in response.data
    )

    record = get_record(app, temporary_record, 1)

    assert record["grade"] == "F"
    assert record["earned_credits"] == 0

    summary = get_summary(app, 1)

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.04")
    )

    assert summary["progress"]["earned_credit_hours"] == 18


def test_update_invalid_grade_rejected(
    app, student_client, record_data, temporary_record
):

    data = record_data.copy()
    data["grade"] = "Z"

    response = submit_record(
        student_client,
        f"{BASE_URL}/{temporary_record}/edit",
        data
    )

    assert response.status_code == 200

    record = get_record(app, temporary_record, 1)

    assert record["grade"] == "A"
    assert record["earned_credits"] == 3


def test_update_duplicate_attempt_rejected(
    app, student_client, record_data, temporary_record
):

    data = {
        "course_id": "1",
        "term_id": "1",
        "grade": "B"
    }

    response = submit_record(
        student_client,
        f"{BASE_URL}/{temporary_record}/edit",
        data
    )

    assert response.status_code == 200

    assert (
        b"A record for this course and academic term already exists."
        in response.data
    )

    record = get_record(app, temporary_record, 1)

    assert record["course_id"] == 4
    assert record["term_id"] == 3
    assert record["grade"] == "A"


def test_update_without_changes(
    app, student_client, record_data, temporary_record
):

    response = submit_record(
        student_client,
        f"{BASE_URL}/{temporary_record}/edit",
        record_data
    )

    assert response.status_code == 200

    assert (
        b"No changes were necessary."
        in response.data
    )

    assert len(get_records(app, 1)) == 7


# Delete operations

def test_delete_completed_course(
    app, student_client, temporary_record
):

    response = student_client.get(BASE_URL)

    token = get_csrf_token(response)

    response = student_client.post(
        f"{BASE_URL}/{temporary_record}/delete",
        data={"csrf_token": token},
        follow_redirects=True
    )

    assert response.status_code == 200

    assert (
        b"Completed course deleted successfully."
        in response.data
    )

    assert get_record(app, temporary_record, 1) is None

    summary = get_summary(app, 1)

    assert len(summary["records"]) == 6

    assert summary["cumulative_gpa"]["gpa"] == (
        Decimal("3.55")
    )

    assert summary["progress"]["earned_credit_hours"] == 18


def test_delete_using_get_rejected(
    app, student_client, temporary_record
):

    response = student_client.get(
        f"{BASE_URL}/{temporary_record}/delete"
    )

    assert response.status_code == 405

    assert get_record(
        app, temporary_record, 1
    ) is not None


# Student ownership

def test_other_student_record_not_visible(
    app, eyad_client, temporary_record
):

    response = eyad_client.get(BASE_URL)

    assert response.status_code == 200

    assert len(get_records(app, 2)) == 5

    assert get_record(
        app, temporary_record, 2
    ) is None

    assert (
        f"{BASE_URL}/{temporary_record}/edit".encode()
        not in response.data
    )


def test_other_student_edit_page_rejected(
    eyad_client, temporary_record
):

    response = eyad_client.get(
        f"{BASE_URL}/{temporary_record}/edit"
    )

    assert response.status_code == 404


def test_other_student_update_rejected(
    app, eyad_client, record_data, temporary_record
):

    response = eyad_client.get(
        f"{BASE_URL}/add"
    )

    token = get_csrf_token(response)

    data = record_data.copy()

    data["grade"] = "F"
    data["csrf_token"] = token
    data["student_id"] = "1"

    response = eyad_client.post(
        f"{BASE_URL}/{temporary_record}/edit",
        data=data
    )

    assert response.status_code == 404

    record = get_record(app, temporary_record, 1)

    assert record["grade"] == "A"
    assert record["earned_credits"] == 3


def test_other_student_delete_rejected(
    app, eyad_client, temporary_record
):

    response = eyad_client.get(
        f"{BASE_URL}/add"
    )

    token = get_csrf_token(response)

    response = eyad_client.post(
        f"{BASE_URL}/{temporary_record}/delete",
        data={
            "csrf_token": token,
            "student_id": "1"
        }
    )

    assert response.status_code == 404

    assert get_record(
        app, temporary_record, 1
    ) is not None


def test_nonexistent_record_edit(student_client):

    response = student_client.get(
        f"{BASE_URL}/999999/edit"
    )

    assert response.status_code == 404


def test_nonexistent_record_delete(student_client):

    response = student_client.get(
        f"{BASE_URL}/add"
    )

    token = get_csrf_token(response)

    response = student_client.post(
        f"{BASE_URL}/999999/delete",
        data={"csrf_token": token}
    )

    assert response.status_code == 404


# Guest authorization

@pytest.mark.parametrize(
    "path",
    [
        BASE_URL,
        f"{BASE_URL}/add",
        f"{BASE_URL}/1/edit"
    ]
)
def test_guest_access_rejected(client, path):

    response = client.get(
        path,
        follow_redirects=False
    )

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


# Administrator authorization

@pytest.mark.parametrize(
    "path",
    [
        BASE_URL,
        f"{BASE_URL}/add",
        f"{BASE_URL}/1/edit"
    ]
)
def test_admin_access_rejected(admin_client, path):

    response = admin_client.get(path)

    assert response.status_code == 403
    assert b"Access Denied" in response.data


def test_admin_create_rejected(
    app, admin_client, record_data
):

    response = admin_client.get("/admin/dashboard")

    token = get_csrf_token(response)

    data = record_data.copy()
    data["csrf_token"] = token

    response = admin_client.post(
        f"{BASE_URL}/add",
        data=data
    )

    assert response.status_code == 403

    assert len(get_records(app, 1)) == 6
    assert len(get_records(app, 2)) == 5


def test_admin_delete_rejected(
    app, admin_client, temporary_record
):

    response = admin_client.get("/admin/dashboard")

    token = get_csrf_token(response)

    response = admin_client.post(
        f"{BASE_URL}/{temporary_record}/delete",
        data={"csrf_token": token}
    )

    assert response.status_code == 403

    assert get_record(
        app, temporary_record, 1
    ) is not None


# CSRF protection

def test_create_requires_csrf(
    app, student_client, record_data
):

    response = student_client.post(
        f"{BASE_URL}/add",
        data=record_data
    )

    assert response.status_code == 400

    assert len(get_records(app, 1)) == 6


def test_update_requires_csrf(
    app, student_client, record_data, temporary_record
):

    data = record_data.copy()
    data["grade"] = "F"

    response = student_client.post(
        f"{BASE_URL}/{temporary_record}/edit",
        data=data
    )

    assert response.status_code == 400

    record = get_record(app, temporary_record, 1)

    assert record["grade"] == "A"


def test_delete_requires_csrf(
    app, student_client, temporary_record
):

    response = student_client.post(
        f"{BASE_URL}/{temporary_record}/delete"
    )

    assert response.status_code == 400

    assert get_record(
        app, temporary_record, 1
    ) is not None


# Database integrity

def test_database_duplicate_constraint(
    app, temporary_record
):

    with app.app_context():

        repository = CompletedCourseRepository()

        duplicate = CompletedCourse(
            student_id=1,
            course_id=4,
            term_id=3,
            grade="B",
            earned_credits=3
        )

        with pytest.raises(IntegrityError):

            repository.create(duplicate)

        records = repository.find_by_student_id(1)

        assert len(records) == 7

        original = repository.find_by_id(
            temporary_record, 1
        )

        assert original["grade"] == "A"


def test_repository_cross_student_update(
    app, temporary_record
):

    with app.app_context():

        repository = CompletedCourseRepository()

        forged_record = CompletedCourse(
            completed_course_id=temporary_record,
            student_id=2,
            course_id=4,
            term_id=3,
            grade="F",
            earned_credits=0
        )

        affected_rows = repository.update(
            forged_record
        )

        assert affected_rows == 0

        original = repository.find_by_id(
            temporary_record, 1
        )

        assert original["grade"] == "A"


def test_repository_cross_student_delete(
    app, temporary_record
):

    with app.app_context():

        repository = CompletedCourseRepository()

        affected_rows = repository.delete(
            temporary_record, 2
        )

        assert affected_rows == 0

        assert repository.find_by_id(
            temporary_record, 1
        ) is not None


# Response caching

def test_completed_courses_not_cached(student_client):

    response = student_client.get(BASE_URL)

    assert response.status_code == 200

    assert "no-store" in response.headers["Cache-Control"]
    assert "private" in response.headers["Cache-Control"]


# Repeated course attempts

def test_repeated_course_attempt(app, student_client):

    with app.app_context():

        repository = CompletedCourseRepository()

        assert not repository.attempt_exists(
            1, 1, 3
        )

    try:

        data = {
            "course_id": "1",
            "term_id": "3",
            "grade": "A"
        }

        response = submit_record(
            student_client,
            f"{BASE_URL}/add",
            data
        )

        assert response.status_code == 200

        assert (
            b"Completed course added successfully."
            in response.data
        )

        summary = get_summary(app, 1)

        assert len(summary["records"]) == 7

        assert summary["cumulative_gpa"]["gpa"] == (
            Decimal("3.61")
        )

        progress = summary["progress"]

        assert progress["completed_courses"] == 6
        assert progress["earned_credit_hours"] == 18
        assert progress["remaining_credit_hours"] == 126

    finally:

        with app.app_context():

            db = get_db()
            cursor = db.cursor()

            try:

                cursor.execute("SELECT DATABASE()")

                assert cursor.fetchone()[0] == (
                    "academic_planner_test"
                )

                cursor.execute(
                    """
                    DELETE FROM CompletedCourses
                    WHERE student_id = %s
                        AND course_id = %s
                        AND term_id = %s
                    """,
                    (1, 1, 3)
                )

                db.commit()

            except Exception:

                db.rollback()
                raise

            finally:

                cursor.close()