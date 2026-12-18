import re
from unittest.mock import Mock

import pytest
from mysql.connector import DatabaseError, ProgrammingError, errorcode

from src.app.repositories.repository_factory import RepositoryFactory


def set_session(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


@pytest.mark.parametrize("errno", [
    errorcode.CR_CONN_HOST_ERROR,
    errorcode.CR_SERVER_GONE_ERROR,
    errorcode.CR_SERVER_LOST,
])
def test_database_outage_returns_safe_retry_page(client, monkeypatch, errno):
    set_session(client, 2)
    connect = Mock(side_effect=DatabaseError(msg="private hostname and credential detail", errno=errno))
    monkeypatch.setattr("src.app.database.mysql.connector.connect", connect)

    response = client.get("/student/dashboard")

    assert response.status_code == 503
    assert response.headers["Retry-After"] == "30"
    assert "no-store" in response.headers["Cache-Control"]
    assert b"temporarily unavailable" in response.data
    assert b"try again shortly" in response.data
    assert b"private hostname" not in response.data
    assert b"credential detail" not in response.data
    connect.assert_called_once()


def test_unrelated_database_error_is_not_reported_as_outage(client, monkeypatch):
    set_session(client, 2)
    monkeypatch.setattr("src.app.database.mysql.connector.connect", Mock(
        side_effect=ProgrammingError(msg="query error", errno=errorcode.ER_PARSE_ERROR)
    ))

    with pytest.raises(ProgrammingError):
        client.get("/student/dashboard")


def test_profile_redirects_guest(client):
    response = client.get("/student/profile")
    assert response.status_code == 302
    assert "/auth/login" in response.location


def test_profile_rejects_administrator(client, monkeypatch):
    repository = Mock()
    repository.find_by_id.return_value = {
        "user_id": 1, "full_name": "Seif", "email": "seif@example.com", "role": "admin"
    }
    repository.find_admin_by_user_id.return_value = {"admin_id": 1}
    monkeypatch.setattr(RepositoryFactory, "create_user_repository", lambda: repository)
    set_session(client, 1)

    response = client.get("/student/profile")

    assert response.status_code == 403
    repository.find_student_by_user_id.assert_not_called()


def test_profile_uses_only_authenticated_student_identity(client, monkeypatch):
    repository = Mock()
    repository.find_by_id.return_value = {
        "user_id": 2, "full_name": "Mohab", "email": "mohab@example.com", "role": "student"
    }
    repository.find_student_by_user_id.return_value = {
        "student_id": 1, "student_number": "20240001", "program_name": "Computer Science"
    }
    monkeypatch.setattr(RepositoryFactory, "create_user_repository", lambda: repository)
    set_session(client, 2)

    response = client.get("/student/profile?student_id=2&user_id=3")

    assert response.status_code == 200
    assert b"mohab@example.com" in response.data
    assert b"20240001" in response.data
    assert b"Computer Science" in response.data
    assert b"eyad@example.com" not in response.data
    assert "no-store" in response.headers["Cache-Control"]
    repository.find_by_id.assert_called_once_with(2)
    repository.find_student_by_user_id.assert_called_once_with(2)


@pytest.mark.parametrize("email,student_number,other_email", [
    ("mohab@example.com", "20240001", "eyad@example.com"),
    ("eyad@example.com", "20240002", "mohab@example.com"),
])
def test_profile_seeded_student_integration(client, email, student_number, other_email):
    page = client.get("/auth/login")
    token = re.search(r'name="csrf_token"\s+value="([^"]+)"', page.get_data(as_text=True))
    assert token is not None
    response = client.post("/auth/login", data={
        "email": email, "password": "Planner123!", "csrf_token": token.group(1)
    })
    assert response.status_code == 302

    response = client.get("/student/profile")
    assert response.status_code == 200
    assert email.encode() in response.data
    assert student_number.encode() in response.data
    assert b"Data Science and Artificial Intelligence" in response.data
    assert other_email.encode() not in response.data
    assert b"password_hash" not in response.data
