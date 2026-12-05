from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.app.services.progress_service import ProgressService


@pytest.fixture
def service():

    service = ProgressService()

    service.completed_course_repository = Mock()

    service.completed_course_repository.get_program_requirements.return_value = {
        "program_id": 1,
        "program_name": "Data Science and Artificial Intelligence",
        "required_credit_hours": 144
    }

    service.completed_course_repository.find_by_student_id.return_value = []

    return service


def make_record(
    record_id,
    course_id,
    grade="A",
    credit_hours=3,
    earned_credits=3
):

    return {
        "completed_course_id": record_id,
        "course_id": course_id,
        "grade": grade,
        "credit_hours": credit_hours,
        "earned_credits": earned_credits
    }


def test_empty_academic_history(service):

    result = service.calculate_credit_statistics([])

    assert result["total_attempts"] == 0
    assert result["completed_courses"] == 0
    assert result["earned_credit_hours"] == 0
    assert result["attempted_credit_hours"] == 0


def test_passed_courses(service):

    records = [
        make_record(1, 1),
        make_record(2, 2, "B")
    ]

    result = service.calculate_credit_statistics(records)

    assert result["total_attempts"] == 2
    assert result["completed_courses"] == 2
    assert result["passed_attempts"] == 2
    assert result["earned_credit_hours"] == 6


def test_failed_course(service):

    records = [
        make_record(1, 1, "F", 3, 0)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["failed_attempts"] == 1
    assert result["completed_courses"] == 0
    assert result["earned_credit_hours"] == 0
    assert result["attempted_credit_hours"] == 3


def test_mixed_passed_and_failed_courses(service):

    records = [
        make_record(1, 1, "A"),
        make_record(2, 2, "F", 3, 0)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["passed_attempts"] == 1
    assert result["failed_attempts"] == 1
    assert result["earned_credit_hours"] == 3
    assert result["attempted_credit_hours"] == 6


def test_repeated_passed_course(service):

    records = [
        make_record(1, 1, "B"),
        make_record(2, 1, "A")
    ]

    result = service.calculate_credit_statistics(records)

    assert result["total_attempts"] == 2
    assert result["unique_attempted_courses"] == 1
    assert result["completed_courses"] == 1
    assert result["passed_attempts"] == 2
    assert result["repeated_attempts"] == 1
    assert result["earned_credit_hours"] == 3
    assert result["attempted_credit_hours"] == 6


def test_failed_then_passed_course(service):

    records = [
        make_record(1, 1, "F", 3, 0),
        make_record(2, 1, "A")
    ]

    result = service.calculate_credit_statistics(records)

    assert result["completed_courses"] == 1
    assert result["failed_attempts"] == 1
    assert result["passed_attempts"] == 1
    assert result["repeated_attempts"] == 1
    assert result["earned_credit_hours"] == 3


def test_repeated_course_uses_maximum_earned_credits(service):

    records = [
        make_record(1, 1, "B", 3, 2),
        make_record(2, 1, "A", 3, 3)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["earned_credit_hours"] == 3
    assert result["completed_courses"] == 1


def test_missing_grade(service):

    records = [
        make_record(1, 1, None)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["unverified_attempts"] == [1]
    assert result["earned_credit_hours"] == 0


def test_zero_earned_credits(service):

    records = [
        make_record(1, 1, "A", 3, 0)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["unverified_attempts"] == [1]
    assert result["completed_courses"] == 0


def test_negative_earned_credits(service):

    records = [
        make_record(1, 1, "A", 3, -1)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["unverified_attempts"] == [1]
    assert result["earned_credit_hours"] == 0


def test_excessive_earned_credits(service):

    records = [
        make_record(1, 1, "A", 3, 5)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["unverified_attempts"] == [1]
    assert result["earned_credit_hours"] == 0


def test_grade_normalization(service):

    records = [
        make_record(1, 1, " f ", 3, 0)
    ]

    result = service.calculate_credit_statistics(records)

    assert result["failed_attempts"] == 1
    assert result["unverified_attempts"] == []


def test_progress_percentage(service):

    result = service.calculate_progress_percentage(18, 144)

    assert result == Decimal("12.50")


def test_progress_percentage_rounding(service):

    result = service.calculate_progress_percentage(15, 144)

    assert result == Decimal("10.42")


def test_zero_progress(service):

    result = service.calculate_progress_percentage(0, 144)

    assert result == Decimal("0.00")


def test_full_progress(service):

    result = service.calculate_progress_percentage(144, 144)

    assert result == Decimal("100.00")


def test_progress_above_required_credits(service):

    result = service.calculate_progress_percentage(150, 144)

    assert result == Decimal("100.00")


def test_negative_progress(service):

    result = service.calculate_progress_percentage(-3, 144)

    assert result == Decimal("0.00")


def test_zero_required_credits(service):

    result = service.calculate_progress_percentage(18, 0)

    assert result is None


def test_negative_required_credits(service):

    result = service.calculate_progress_percentage(18, -144)

    assert result is None


def test_get_academic_progress(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(i, i)
        for i in range(1, 7)
    ]

    result = service.get_academic_progress(1)

    assert result["student_id"] == 1
    assert result["program_id"] == 1
    assert result["completed_courses"] == 6
    assert result["earned_credit_hours"] == 18
    assert result["required_credit_hours"] == 144
    assert result["remaining_credit_hours"] == 126
    assert result["progress_percentage"] == Decimal("12.50")
    assert result["is_estimate"] is True
    assert result["error"] is None
    assert result["warning"] is None

    service.completed_course_repository.get_program_requirements.assert_called_once_with(1)

    service.completed_course_repository.find_by_student_id.assert_called_once_with(1)


def test_progress_without_completed_courses(service):

    result = service.get_academic_progress(1)

    assert result["completed_courses"] == 0
    assert result["earned_credit_hours"] == 0
    assert result["remaining_credit_hours"] == 144
    assert result["progress_percentage"] == Decimal("0.00")


def test_missing_student_program(service):

    service.completed_course_repository.get_program_requirements.return_value = None

    result = service.get_academic_progress(999)

    assert result["error"] == (
        "Student academic program information is unavailable."
    )

    service.completed_course_repository.find_by_student_id.assert_not_called()


def test_invalid_program_credit_requirement(service):

    service.completed_course_repository.get_program_requirements.return_value = {
        "program_id": 1,
        "program_name": "Test Program",
        "required_credit_hours": 0
    }

    result = service.get_academic_progress(1)

    assert result["remaining_credit_hours"] is None
    assert result["progress_percentage"] is None
    assert result["warning"] is not None


def test_remaining_credits_cannot_be_negative(service):

    service.completed_course_repository.get_program_requirements.return_value = {
        "program_id": 1,
        "program_name": "Test Program",
        "required_credit_hours": 3
    }

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, 1),
        make_record(2, 2)
    ]

    result = service.get_academic_progress(1)

    assert result["earned_credit_hours"] == 6
    assert result["remaining_credit_hours"] == 0
    assert result["progress_percentage"] == Decimal("100.00")