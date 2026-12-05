import pytest

from unittest.mock import Mock
from werkzeug.security import generate_password_hash

from src.app.services.auth_service import AuthService


@pytest.fixture
def auth_service():
    service = AuthService()
    service.user_repository = Mock()

    return service


@pytest.fixture
def student_user():
    return {
        "user_id": 2,
        "full_name": "Mohab",
        "email": "mohab@example.com",
        "password_hash": generate_password_hash("Planner123!"),
        "role": "student"
    }


@pytest.fixture
def admin_user():
    return {
        "user_id": 1,
        "full_name": "Seif",
        "email": "seif@example.com",
        "password_hash": generate_password_hash("Planner123!"),
        "role": "admin"
    }


def test_successful_student_login(auth_service, student_user):
    auth_service.user_repository.find_by_email.return_value = (
        student_user
    )

    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        "Planner123!"
    )

    assert success is True
    assert result["user_id"] == 2
    assert result["role"] == "student"
    assert result["full_name"] == "Mohab"


def test_successful_admin_login(auth_service, admin_user):
    auth_service.user_repository.find_by_email.return_value = (
        admin_user
    )

    success, result = auth_service.authenticate_user(
        "seif@example.com",
        "Planner123!"
    )

    assert success is True
    assert result["user_id"] == 1
    assert result["role"] == "admin"


def test_wrong_password(auth_service, student_user):
    auth_service.user_repository.find_by_email.return_value = (
        student_user
    )

    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        "WrongPassword123!"
    )

    assert success is False
    assert result == "Invalid email or password."


def test_unknown_email(auth_service):
    auth_service.user_repository.find_by_email.return_value = None

    success, result = auth_service.authenticate_user(
        "unknown@example.com",
        "Planner123!"
    )

    assert success is False
    assert result == "Invalid email or password."


def test_empty_email(auth_service):
    success, result = auth_service.authenticate_user(
        "",
        "Planner123!"
    )

    assert success is False
    assert result == "Invalid email or password."

    auth_service.user_repository.find_by_email.assert_not_called()


def test_empty_password(auth_service):
    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        ""
    )

    assert success is False
    assert result == "Invalid email or password."

    auth_service.user_repository.find_by_email.assert_not_called()


def test_email_normalization(auth_service, student_user):
    auth_service.user_repository.find_by_email.return_value = (
        student_user
    )

    success, result = auth_service.authenticate_user(
        "  MOHAB@EXAMPLE.COM  ",
        "Planner123!"
    )

    assert success is True

    auth_service.user_repository.find_by_email.assert_called_once_with(
        "mohab@example.com"
    )


def test_password_hash_not_exposed(auth_service, student_user):
    auth_service.user_repository.find_by_email.return_value = (
        student_user
    )

    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        "Planner123!"
    )

    assert success is True
    assert "password_hash" not in result
    assert "password" not in result


def test_unsupported_role(auth_service, student_user):
    student_user["role"] = "unknown"

    auth_service.user_repository.find_by_email.return_value = (
        student_user
    )

    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        "Planner123!"
    )

    assert success is False
    assert result == "Invalid email or password."


def test_excessively_long_email(auth_service):
    success, result = auth_service.authenticate_user(
        "a" * 151 + "@example.com",
        "Planner123!"
    )

    assert success is False
    assert result == "Invalid email or password."

    auth_service.user_repository.find_by_email.assert_not_called()


def test_excessively_long_password(auth_service):
    success, result = auth_service.authenticate_user(
        "mohab@example.com",
        "A" * 129
    )

    assert success is False
    assert result == "Invalid email or password."

    auth_service.user_repository.find_by_email.assert_not_called()


def test_generic_error_message(auth_service, student_user):
    auth_service.user_repository.find_by_email.side_effect = [
        student_user,
        None
    ]

    wrong_password_result = auth_service.authenticate_user(
        "mohab@example.com",
        "WrongPassword123!"
    )

    unknown_email_result = auth_service.authenticate_user(
        "unknown@example.com",
        "Planner123!"
    )

    assert wrong_password_result == unknown_email_result
    assert wrong_password_result == (
        False,
        "Invalid email or password."
    )