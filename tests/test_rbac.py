from unittest.mock import Mock

import pytest

from flask import session, g
from werkzeug.exceptions import Forbidden

from src.app.utils.auth_decorators import (
    login_required,
    role_required,
    get_current_student_id,
    require_student_ownership
)

from src.app.repositories.repository_factory import (
    RepositoryFactory
)


@pytest.fixture
def repository(monkeypatch):

    mock_repository = Mock()

    monkeypatch.setattr(
        RepositoryFactory,
        "create_user_repository",
        lambda: mock_repository
    )

    return mock_repository


@pytest.fixture
def student_user():

    return {
        "user_id": 2,
        "full_name": "Mohab",
        "email": "mohab@example.com",
        "role": "student",
        "password_hash": "test-hash"
    }


@pytest.fixture
def admin_user():

    return {
        "user_id": 1,
        "full_name": "Seif",
        "email": "seif@example.com",
        "role": "admin",
        "password_hash": "test-hash"
    }


@pytest.fixture
def student_record():

    return {
        "student_id": 1,
        "user_id": 2,
        "program_id": 1,
        "student_number": "20240001"
    }


@pytest.fixture
def admin_record():

    return {
        "admin_id": 1,
        "user_id": 1
    }


# Test 1: Unauthenticated users are redirected

def test_login_required_guest(app, repository):

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session.clear()

        response = protected_view()

        assert response.status_code == 302
        assert "/auth/login" in response.location

        repository.find_by_id.assert_not_called()


# Test 2: Valid student authentication

def test_authenticated_student(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @login_required
    def protected_view():
        return "Student content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        assert protected_view() == "Student content"
        assert g.current_user["role"] == "student"
        assert g.current_student == student_record
        assert g.current_admin is None

        repository.find_by_id.assert_called_once_with(2)

        repository.find_student_by_user_id.assert_called_once_with(
            2
        )


# Test 3: Valid administrator authentication

def test_authenticated_admin(
    app,
    repository,
    admin_user,
    admin_record
):

    repository.find_by_id.return_value = admin_user

    repository.find_admin_by_user_id.return_value = (
        admin_record
    )

    @login_required
    def protected_view():
        return "Administrator content"

    with app.test_request_context("/"):

        session["user_id"] = 1

        assert protected_view() == "Administrator content"
        assert g.current_user["role"] == "admin"
        assert g.current_admin == admin_record
        assert g.current_student is None


# Test 4: Deleted or nonexistent account

def test_nonexistent_user(app, repository):

    repository.find_by_id.return_value = None

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session["user_id"] = 999

        response = protected_view()

        assert response.status_code == 302
        assert "/auth/login" in response.location
        assert "user_id" not in session


# Test 5: Unsupported database role

def test_invalid_database_role(
    app,
    repository,
    student_user
):

    student_user["role"] = "unknown"

    repository.find_by_id.return_value = student_user

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        response = protected_view()

        assert response.status_code == 302
        assert "user_id" not in session


# Test 6: Student account without student record

def test_missing_student_record(
    app,
    repository,
    student_user
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = None

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        with pytest.raises(Forbidden):
            protected_view()

        assert "user_id" not in session


# Test 7: Administrator without administrator record

def test_missing_admin_record(
    app,
    repository,
    admin_user
):

    repository.find_by_id.return_value = admin_user

    repository.find_admin_by_user_id.return_value = None

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session["user_id"] = 1

        with pytest.raises(Forbidden):
            protected_view()

        assert "user_id" not in session


# Test 8: Student role is permitted

def test_student_role_allowed(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @role_required("student")
    def student_view():
        return "Student content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        assert student_view() == "Student content"


# Test 9: Administrator role is permitted

def test_admin_role_allowed(
    app,
    repository,
    admin_user,
    admin_record
):

    repository.find_by_id.return_value = admin_user

    repository.find_admin_by_user_id.return_value = (
        admin_record
    )

    @role_required("admin")
    def admin_view():
        return "Administrator content"

    with app.test_request_context("/"):

        session["user_id"] = 1

        assert admin_view() == "Administrator content"


# Test 10: Student cannot access administrator operation

def test_student_role_denied(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @role_required("admin")
    def admin_view():
        return "Administrator content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        with pytest.raises(Forbidden):
            admin_view()


# Test 11: Administrator cannot access student operation

def test_admin_role_denied(
    app,
    repository,
    admin_user,
    admin_record
):

    repository.find_by_id.return_value = admin_user

    repository.find_admin_by_user_id.return_value = (
        admin_record
    )

    @role_required("student")
    def student_view():
        return "Student content"

    with app.test_request_context("/"):

        session["user_id"] = 1

        with pytest.raises(Forbidden):
            student_view()


# Test 12: Multiple permitted roles

def test_multiple_allowed_roles(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @role_required("student", "admin")
    def shared_view():
        return "Shared content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        assert shared_view() == "Shared content"


# Test 13: Empty role configuration is rejected

def test_empty_allowed_roles():

    with pytest.raises(ValueError):
        role_required()


# Test 14: Invalid role configuration is rejected

def test_invalid_allowed_role():

    with pytest.raises(ValueError):
        role_required("manager")


# Test 15: Database role overrides stale session role

def test_database_role_overrides_session(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @role_required("admin")
    def admin_view():
        return "Administrator content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        # Simulate incorrect or outdated session information
        session["role"] = "admin"

        with pytest.raises(Forbidden):
            admin_view()

        assert session["role"] == "student"


# Test 16: Password hash is excluded from request identity

def test_password_hash_not_exposed(
    app,
    repository,
    student_user,
    student_record
):

    repository.find_by_id.return_value = student_user

    repository.find_student_by_user_id.return_value = (
        student_record
    )

    @login_required
    def protected_view():
        return "Protected content"

    with app.test_request_context("/"):

        session["user_id"] = 2

        protected_view()

        assert "password_hash" not in g.current_user
        assert "password_hash" not in session


# Test 17: Retrieve authenticated student ID

def test_get_current_student_id(app, student_record):

    with app.test_request_context("/"):

        g.current_student = student_record

        assert get_current_student_id() == 1


# Test 18: Missing student identity is rejected

def test_get_current_student_id_without_student(app):

    with app.test_request_context("/"):

        g.current_student = None

        with pytest.raises(Forbidden):
            get_current_student_id()


# Test 19: Student can access their own records

def test_student_ownership_allowed(app, student_record):

    with app.test_request_context("/"):

        g.current_student = student_record

        assert require_student_ownership(1) is None


# Test 20: Student cannot access another student's records

def test_student_ownership_denied(app, student_record):

    with app.test_request_context("/"):

        g.current_student = student_record

        with pytest.raises(Forbidden):
            require_student_ownership(2)


# Test 21: Administrator cannot use student ownership helper

def test_admin_student_ownership_denied(app, admin_record):

    with app.test_request_context("/"):

        g.current_student = None
        g.current_admin = admin_record

        with pytest.raises(Forbidden):
            require_student_ownership(1)