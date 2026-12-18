from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from mysql.connector import IntegrityError

from src.app.services.admin_course_service import AdminCourseService, CourseAdminError, CourseNotFound


DATA = {"course_code": " abc1 ", "course_title": " Title ",
        "department": " CS ", "credit_hours": "3", "description": " Details "}


@pytest.fixture
def service():
    repo = Mock()
    @contextmanager
    def transaction():
        yield
    repo.transaction.side_effect = transaction
    repo.lock_course.return_value = {"course_id": 1, "credit_hours": 3}
    repo.course_references.return_value = []
    return AdminCourseService(repo)


def test_validate_course_normalizes_values(service):
    course = service.validate(DATA)
    assert (course.course_code, course.course_title, course.department,
            course.credit_hours, course.description) == ("ABC1", "Title", "CS", 3, "Details")


@pytest.mark.parametrize("field,value", [
    ("course_code", ""), ("course_code", "x"*21), ("course_title", " "),
    ("department", ""), ("credit_hours", "0"), ("credit_hours", "-1"),
    ("credit_hours", "2.5"), ("credit_hours", "2147483648"),
    ("description", "é"*33000),
])
def test_invalid_course_is_not_written(service, field, value):
    with pytest.raises(CourseAdminError):
        service.create({**DATA, field: value})
    service.repository.create_course.assert_not_called()


def test_duplicate_course_is_explained(service):
    service.repository.create_course.side_effect = IntegrityError(errno=1062)
    with pytest.raises(CourseAdminError, match="already exists"):
        service.create(DATA)


def test_missing_course_cannot_be_edited(service):
    service.repository.lock_course.return_value = None
    with pytest.raises(CourseNotFound):
        service.update(999, DATA)
    service.repository.update_course.assert_not_called()


def test_historical_credit_hours_are_protected(service):
    service.repository.course_references.return_value = ["completed academic records"]
    with pytest.raises(CourseAdminError, match="Credit hours cannot change"):
        service.update(1, {**DATA, "credit_hours": "4"})
    service.repository.update_course.assert_not_called()


@pytest.mark.parametrize("reference", [
    "completed academic records", "prerequisite relationships",
    "section offerings", "degree requirements",
])
def test_referenced_course_cannot_be_deleted(service, reference):
    service.repository.course_references.return_value = [reference]
    with pytest.raises(CourseAdminError, match="Deactivate"):
        service.delete(1, "yes")
    service.repository.delete_course.assert_not_called()


def test_delete_requires_confirmation(service):
    with pytest.raises(CourseAdminError, match="Confirm"):
        service.delete(1, None)
    service.repository.delete_course.assert_not_called()


def test_deactivation_requires_confirmation(service):
    with pytest.raises(CourseAdminError, match="Confirm"):
        service.set_active(1, "deactivate", None)
    service.repository.set_course_active.assert_not_called()


def test_valid_operations(service):
    service.repository.create_course.return_value = 7
    assert service.create(DATA) == 7
    service.update(1, DATA)
    service.set_active(1, "deactivate", "yes")
    service.repository.set_course_active.assert_called_with(1, False)
    service.set_active(1, "activate", None)
    service.repository.set_course_active.assert_called_with(1, True)
    service.delete(1, "yes")
    service.repository.delete_course.assert_called_once_with(1)


def test_repository_transaction_commit_and_rollback():
    from unittest.mock import PropertyMock, patch
    from src.app.repositories.course_repository import CourseRepository

    db = Mock()
    with patch.object(CourseRepository, "db", new_callable=PropertyMock, return_value=db):
        repository = CourseRepository()
        with repository.transaction():
            pass
        db.commit.assert_called_once()
        db.rollback.assert_not_called()
        with pytest.raises(RuntimeError):
            with repository.transaction():
                raise RuntimeError("failed write")
        db.rollback.assert_called_once()
        db.commit.assert_called_once()
