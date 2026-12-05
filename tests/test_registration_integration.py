import re
from uuid import uuid4

import pytest
from werkzeug.security import check_password_hash

from src.app.database import get_db


@pytest.fixture
def registration_data(app):
    unique_id = uuid4().hex[:12]

    data = {
        "full_name": "Integration Test Student",
        "email": f"test_{unique_id}@zewailcity.edu.eg",
        "student_number": f"TEST{unique_id}",
        "program_id": "1",
        "password": "Test123!",
        "confirm_password": "Test123!"
    }

    yield data

    # Remove the test account after each test
    with app.app_context():
        db = get_db()
        cursor = db.cursor()

        try:
            cursor.execute(
                "DELETE FROM Students WHERE user_id IN "
                "(SELECT user_id FROM Users WHERE email = %s)",
                (data["email"],)
            )

            cursor.execute(
                "DELETE FROM Users WHERE email = %s",
                (data["email"],)
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

        finally:
            cursor.close()


def submit_registration(client, data):
    response = client.get("/auth/register")

    assert response.status_code == 200

    token_match = re.search(
        rb'name="csrf_token"\s+value="([^"]+)"',
        response.data
    )

    assert token_match is not None

    form_data = data.copy()
    form_data["csrf_token"] = token_match.group(1).decode()

    return client.post(
        "/auth/register",
        data=form_data,
        follow_redirects=True
    )


def test_registration_page(client):
    response = client.get("/auth/register")

    assert response.status_code == 200
    assert b"Create Student Account" in response.data
    assert b"csrf_token" in response.data
    assert b"Data Science and Artificial Intelligence" in response.data


def test_registration_requires_csrf(client):
    response = client.post("/auth/register", data={})

    assert response.status_code == 400


def test_registration_creates_student(
    app,
    client,
    registration_data
):
    response = submit_registration(
        client,
        registration_data
    )

    assert response.status_code == 200
    assert b"Account created successfully." in response.data

    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT
                    u.user_id,
                    u.full_name,
                    u.email,
                    u.password_hash,
                    u.role,
                    s.student_number,
                    s.program_id
                FROM Users u
                JOIN Students s
                    ON u.user_id = s.user_id
                WHERE u.email = %s
                """,
                (registration_data["email"],)
            )

            account = cursor.fetchone()

            assert account is not None

            assert account["full_name"] == registration_data["full_name"]
            assert account["email"] == registration_data["email"]
            assert account["role"] == "student"

            assert (
                account["student_number"]
                == registration_data["student_number"]
            )

            assert account["program_id"] == 1

            assert (
                account["password_hash"]
                != registration_data["password"]
            )

            assert check_password_hash(
                account["password_hash"],
                registration_data["password"]
            )

        finally:
            cursor.close()


def test_duplicate_registration_rejected(
    app,
    client,
    registration_data
):
    first_response = submit_registration(
        client,
        registration_data
    )

    assert b"Account created successfully." in first_response.data

    second_response = submit_registration(
        client,
        registration_data
    )

    assert second_response.status_code == 200
    assert b"Email is already registered." in second_response.data
    assert b"Student number is already registered." in second_response.data

    with app.app_context():
        cursor = get_db().cursor()

        try:
            cursor.execute(
                "SELECT COUNT(*) FROM Users WHERE email = %s",
                (registration_data["email"],)
            )

            assert cursor.fetchone()[0] == 1

        finally:
            cursor.close()


def test_invalid_registration_creates_no_account(
    app,
    client,
    registration_data
):
    data = registration_data.copy()
    data["confirm_password"] = "Wrong123!"

    response = submit_registration(client, data)

    assert response.status_code == 200
    assert b"Passwords do not match." in response.data

    with app.app_context():
        cursor = get_db().cursor()

        try:
            cursor.execute(
                "SELECT COUNT(*) FROM Users WHERE email = %s",
                (data["email"],)
            )

            assert cursor.fetchone()[0] == 0

        finally:
            cursor.close()