from decimal import Decimal
from unittest.mock import Mock

import pytest

from mysql.connector.errors import IntegrityError

from src.app.models.completed_course import CompletedCourse
from src.app.services.academic_record_service import AcademicRecordService


@pytest.fixture
def service():

    service = AcademicRecordService()

    service.completed_course_repository = Mock()
    service.gpa_service = Mock()
    service.progress_service = Mock()

    repository = service.completed_course_repository

    repository.find_course_by_id.return_value = {
        "course_id": 4,
        "course_code": "CSAI203",
        "credit_hours": 3,
        "is_active": 1
    }

    repository.find_term_by_id.return_value = {
        "term_id": 3,
        "term_name": "Fall 2026"
    }

    repository.attempt_exists.return_value = False

    repository.find_by_id.return_value = {
        "completed_course_id": 12,
        "student_id": 1,
        "course_id": 4,
        "term_id": 3,
        "grade": "A",
        "earned_credits": 3
    }

    repository.find_by_student_id.return_value = []

    repository.get_courses.return_value = [
        repository.find_course_by_id.return_value
    ]

    repository.get_academic_terms.return_value = [
        repository.find_term_by_id.return_value
    ]

    repository.create.return_value = 12
    repository.update.return_value = 1
    repository.delete.return_value = 1

    service.gpa_service.get_grading_scale.return_value = (
        {
            "scale_id": 1,
            "scale_name": "Standard 4.0 Scale",
            "grade_points": {
                "A": Decimal("4.00"),
                "B": Decimal("3.00"),
                "C": Decimal("2.00"),
                "F": Decimal("0.00")
            }
        },
        None
    )

    return service


# Academic record retrieval

def test_get_completed_courses(service):

    records = [
        {"completed_course_id": 1},
        {"completed_course_id": 2}
    ]

    service.completed_course_repository.find_by_student_id.return_value = records

    result = service.get_completed_courses(1)

    assert result == records

    service.completed_course_repository.find_by_student_id.assert_called_once_with(1)


def test_get_owned_completed_course(service):

    result = service.get_completed_course(1, 12)

    assert result["completed_course_id"] == 12
    assert result["student_id"] == 1

    service.completed_course_repository.find_by_id.assert_called_once_with(12, 1)


def test_get_unavailable_completed_course(service):

    service.completed_course_repository.find_by_id.return_value = None

    result = service.get_completed_course(2, 12)

    assert result is None

    service.completed_course_repository.find_by_id.assert_called_once_with(12, 2)


# Form options

def test_get_form_options(service):

    result = service.get_form_options()

    assert len(result["courses"]) == 1
    assert len(result["terms"]) == 1
    assert result["grades"] == ["A", "B", "C", "F"]
    assert result["scale_name"] == "Standard 4.0 Scale"
    assert result["error"] is None


def test_form_options_without_grading_scale(service):

    service.gpa_service.get_grading_scale.return_value = (
        None,
        "No active grading scale is configured."
    )

    result = service.get_form_options()

    assert result["grades"] == []
    assert result["scale_name"] is None
    assert result["error"] is not None


# Academic record validation

def test_valid_academic_record(service):

    record, errors = service.validate_record(
        1, 4, 3, "A"
    )

    assert errors == []
    assert isinstance(record, CompletedCourse)
    assert record.student_id == 1
    assert record.course_id == 4
    assert record.term_id == 3
    assert record.grade == "A"
    assert record.earned_credits == 3


def test_string_ids_and_grade_normalization(service):

    record, errors = service.validate_record(
        1, "4", "3", " a "
    )

    assert errors == []
    assert record.course_id == 4
    assert record.term_id == 3
    assert record.grade == "A"


def test_failed_course_earns_zero_credits(service):

    record, errors = service.validate_record(
        1, 4, 3, "F"
    )

    assert errors == []
    assert record.earned_credits == 0


@pytest.mark.parametrize(
    "course_id",
    ["", None, "abc", 0, -1]
)
def test_invalid_course_id(service, course_id):

    record, errors = service.validate_record(
        1, course_id, 3, "A"
    )

    assert record is None
    assert "Please select a valid course." in errors


def test_nonexistent_course(service):

    service.completed_course_repository.find_course_by_id.return_value = None

    record, errors = service.validate_record(
        1, 999, 3, "A"
    )

    assert record is None
    assert "Selected course does not exist." in errors


@pytest.mark.parametrize(
    "term_id",
    ["", None, "abc", 0, -1]
)
def test_invalid_term_id(service, term_id):

    record, errors = service.validate_record(
        1, 4, term_id, "A"
    )

    assert record is None
    assert "Please select a valid academic term." in errors


def test_nonexistent_term(service):

    service.completed_course_repository.find_term_by_id.return_value = None

    record, errors = service.validate_record(
        1, 4, 999, "A"
    )

    assert record is None
    assert "Selected academic term does not exist." in errors


def test_missing_grade(service):

    record, errors = service.validate_record(
        1, 4, 3, ""
    )

    assert record is None
    assert "Please select a grade." in errors


def test_invalid_grade(service):

    record, errors = service.validate_record(
        1, 4, 3, "Z"
    )

    assert record is None

    assert (
        "Selected grade is not valid "
        "for the configured grading scale."
    ) in errors


def test_missing_grading_scale(service):

    service.gpa_service.get_grading_scale.return_value = (
        None,
        "No active grading scale is configured."
    )

    record, errors = service.validate_record(
        1, 4, 3, "A"
    )

    assert record is None

    assert (
        "No active grading scale is configured."
    ) in errors


def test_duplicate_course_attempt(service):

    service.completed_course_repository.attempt_exists.return_value = True

    record, errors = service.validate_record(
        1, 4, 3, "A"
    )

    assert record is None

    assert (
        "A record for this course and "
        "academic term already exists."
    ) in errors


def test_edit_excludes_current_record_from_duplicate_check(service):

    record, errors = service.validate_record(
        1, 4, 3, "B",
        exclude_record_id=12
    )

    assert errors == []
    assert record.completed_course_id == 12

    service.completed_course_repository.attempt_exists.assert_called_once_with(
        1, 4, 3, 12
    )


# Create operations

def test_add_completed_course(service):

    success, messages = service.add_completed_course(
        1, 4, 3, "A"
    )

    assert success is True

    assert messages == [
        "Completed course added successfully."
    ]

    repository = service.completed_course_repository

    repository.create.assert_called_once()

    saved_record = repository.create.call_args.args[0]

    assert isinstance(saved_record, CompletedCourse)
    assert saved_record.student_id == 1
    assert saved_record.course_id == 4
    assert saved_record.grade == "A"
    assert saved_record.earned_credits == 3


def test_add_invalid_record(service):

    success, messages = service.add_completed_course(
        1, 4, 3, "Z"
    )

    assert success is False
    assert messages

    service.completed_course_repository.create.assert_not_called()


def test_add_duplicate_record(service):

    service.completed_course_repository.attempt_exists.return_value = True

    success, messages = service.add_completed_course(
        1, 4, 3, "A"
    )

    assert success is False

    service.completed_course_repository.create.assert_not_called()


def test_add_database_integrity_error(service):

    service.completed_course_repository.create.side_effect = IntegrityError(
        "Duplicate entry"
    )

    success, messages = service.add_completed_course(
        1, 4, 3, "A"
    )

    assert success is False
    assert "duplicated" in messages[0]


# Update operations

def test_update_completed_course(service):

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "B"
    )

    assert success is True

    assert messages == [
        "Completed course updated successfully."
    ]

    repository = service.completed_course_repository

    repository.update.assert_called_once()

    updated_record = repository.update.call_args.args[0]

    assert updated_record.completed_course_id == 12
    assert updated_record.student_id == 1
    assert updated_record.grade == "B"
    assert updated_record.earned_credits == 3


def test_update_grade_to_failed(service):

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "F"
    )

    assert success is True

    updated_record = (
        service.completed_course_repository
        .update.call_args.args[0]
    )

    assert updated_record.grade == "F"
    assert updated_record.earned_credits == 0


def test_update_unowned_record(service):

    service.completed_course_repository.find_by_id.return_value = None

    success, messages = service.update_completed_course(
        2, 12, 4, 3, "B"
    )

    assert success is False

    assert messages == [
        "Academic record was not found."
    ]

    service.completed_course_repository.find_by_id.assert_called_once_with(12, 2)

    service.completed_course_repository.update.assert_not_called()


def test_update_invalid_grade(service):

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "Z"
    )

    assert success is False

    service.completed_course_repository.update.assert_not_called()


def test_update_duplicate_attempt(service):

    service.completed_course_repository.attempt_exists.return_value = True

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "A"
    )

    assert success is False

    service.completed_course_repository.update.assert_not_called()


def test_update_database_integrity_error(service):

    service.completed_course_repository.update.side_effect = IntegrityError(
        "Duplicate entry"
    )

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "B"
    )

    assert success is False
    assert "duplicated" in messages[0]


def test_update_without_changes(service):

    service.completed_course_repository.update.return_value = 0

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "A"
    )

    assert success is True

    assert messages == [
        "No changes were necessary."
    ]


def test_record_removed_during_update(service):

    repository = service.completed_course_repository

    existing_record = repository.find_by_id.return_value

    repository.find_by_id.side_effect = [
        existing_record,
        None
    ]

    repository.update.return_value = 0

    success, messages = service.update_completed_course(
        1, 12, 4, 3, "B"
    )

    assert success is False

    assert messages == [
        "Academic record was not found."
    ]


# Delete operations

def test_delete_completed_course(service):

    success, messages = service.delete_completed_course(
        1, 12
    )

    assert success is True

    assert messages == [
        "Completed course deleted successfully."
    ]

    service.completed_course_repository.delete.assert_called_once_with(
        12, 1
    )


def test_delete_unowned_record(service):

    service.completed_course_repository.find_by_id.return_value = None

    success, messages = service.delete_completed_course(
        2, 12
    )

    assert success is False

    assert messages == [
        "Academic record was not found."
    ]

    service.completed_course_repository.find_by_id.assert_called_once_with(12, 2)

    service.completed_course_repository.delete.assert_not_called()


def test_delete_database_integrity_error(service):

    service.completed_course_repository.delete.side_effect = IntegrityError(
        "Integrity constraint"
    )

    success, messages = service.delete_completed_course(
        1, 12
    )

    assert success is False

    assert messages == [
        "The academic record could not be deleted."
    ]


def test_delete_record_already_removed(service):

    service.completed_course_repository.delete.return_value = 0

    success, messages = service.delete_completed_course(
        1, 12
    )

    assert success is False

    assert messages == [
        "Academic record was not found."
    ]


# Academic summary

def test_get_academic_summary(service):

    records = [
        {"completed_course_id": 12}
    ]

    cumulative_gpa = {
        "gpa": Decimal("3.55")
    }

    semester_gpas = {
        "semesters": [
            {"term_id": 1, "gpa": Decimal("3.67")}
        ]
    }

    progress = {
        "earned_credit_hours": 18,
        "remaining_credit_hours": 126
    }

    service.completed_course_repository.find_by_student_id.return_value = records

    service.gpa_service.calculate_cumulative_gpa.return_value = cumulative_gpa

    service.gpa_service.calculate_all_semester_gpas.return_value = semester_gpas

    service.progress_service.get_academic_progress.return_value = progress

    result = service.get_academic_summary(1)

    assert result["records"] == records
    assert result["cumulative_gpa"] == cumulative_gpa
    assert result["semester_gpas"] == semester_gpas
    assert result["progress"] == progress
    assert result["is_estimate"] is True

    service.completed_course_repository.find_by_student_id.assert_called_once_with(1)

    service.gpa_service.calculate_cumulative_gpa.assert_called_once_with(1)

    service.gpa_service.calculate_all_semester_gpas.assert_called_once_with(1)

    service.progress_service.get_academic_progress.assert_called_once_with(1)

@pytest.mark.parametrize("operation", ["add", "update"])
def test_academic_record_write_locks_grading_policy_before_course(service, operation):
    # Verify call ordering across both services, not just independent calls.
    calls = Mock()
    calls.attach_mock(service.gpa_service, "gpa")
    calls.attach_mock(service.completed_course_repository, "records")
    if operation == "add":
        success, _ = service.add_completed_course(1, 4, 3, "A")
        write = "create"
    else:
        success, _ = service.update_completed_course(1, 12, 4, 3, "A")
        write = "update"

    assert success
    from unittest.mock import call
    policy_lock = call.gpa.get_grading_scale(lock=True)
    course_lock = call.records.find_course_by_id(4, lock=True)
    assert calls.mock_calls.index(policy_lock) < calls.mock_calls.index(course_lock)
    assert calls.mock_calls.index(course_lock) < next(
        i for i, entry in enumerate(calls.mock_calls)
        if entry[0] == f"records.{write}"
    )
