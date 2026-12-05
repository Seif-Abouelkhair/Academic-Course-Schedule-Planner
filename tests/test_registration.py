from unittest.mock import Mock

import pytest
from werkzeug.security import check_password_hash

from src.app.services.auth_service import AuthService


@pytest.fixture
def auth_service(app):
    service = AuthService()

    repository = Mock()

    repository.email_exists.return_value = False
    repository.student_number_exists.return_value = False
    repository.program_exists.return_value = True
    repository.create_student.return_value = 100

    service.user_repository = repository

    return service


def valid_registration_data():
    return {
        "full_name": "Test Student",
        "email": "teststudent@zewailcity.edu.eg",
        "student_number": "99999999",
        "program_id": 1,
        "password": "Test123!",
        "confirm_password": "Test123!"
    }


def test_valid_registration(app, auth_service):
    with app.app_context():
        errors = auth_service.validate_registration(
            **valid_registration_data()
        )

        assert errors == []


def test_missing_full_name(app, auth_service):
    data = valid_registration_data()
    data["full_name"] = ""

    with app.app_context():
        errors = auth_service.validate_registration(**data)

        assert "Full name is required." in errors


def test_invalid_university_email(app, auth_service):
    data = valid_registration_data()
    data["email"] = "test@gmail.com"

    with app.app_context():
        errors = auth_service.validate_registration(**data)

        assert (
            "Use a university email ending with "
            "@zewailcity.edu.eg."
        ) in errors


def test_duplicate_email(app, auth_service):
    auth_service.user_repository.email_exists.return_value = True

    with app.app_context():
        errors = auth_service.validate_registration(
            **valid_registration_data()
        )

        assert "Email is already registered." in errors


def test_duplicate_student_number(app, auth_service):
    auth_service.user_repository.student_number_exists.return_value = True

    with app.app_context():
        errors = auth_service.validate_registration(
            **valid_registration_data()
        )

        assert "Student number is already registered." in errors


def test_invalid_academic_program(app, auth_service):
    auth_service.user_repository.program_exists.return_value = False

    with app.app_context():
        errors = auth_service.validate_registration(
            **valid_registration_data()
        )

        assert "Invalid academic program." in errors


def test_weak_password(app, auth_service):
    data = valid_registration_data()
    data["password"] = "abc"
    data["confirm_password"] = "abc"

    with app.app_context():
        errors = auth_service.validate_registration(**data)

        assert "Password must contain at least 8 characters." in errors
        assert "Password must contain an uppercase letter." in errors
        assert "Password must contain a number." in errors
        assert "Password must contain a special character." in errors


def test_password_mismatch(app, auth_service):
    data = valid_registration_data()
    data["confirm_password"] = "Different123!"

    with app.app_context():
        errors = auth_service.validate_registration(**data)

        assert "Passwords do not match." in errors


def test_successful_registration(app, auth_service):
    with app.app_context():
        success, messages = auth_service.register_student(
            **valid_registration_data()
        )

        assert success is True
        assert "Account created successfully." in messages

        auth_service.user_repository.create_student.assert_called_once()


def test_password_is_hashed(app, auth_service):
    data = valid_registration_data()

    with app.app_context():
        success, messages = auth_service.register_student(**data)

        assert success is True

        arguments = (
            auth_service.user_repository
            .create_student.call_args.kwargs
        )

        stored_hash = arguments["password_hash"]

        assert stored_hash != data["password"]

        assert check_password_hash(
            stored_hash,
            data["password"]
        )


def test_invalid_registration_does_not_create_account(
    app,
    auth_service
):
    data = valid_registration_data()
    data["email"] = "test@gmail.com"

    with app.app_context():
        success, messages = auth_service.register_student(**data)

        assert success is False

        auth_service.user_repository.create_student.assert_not_called()