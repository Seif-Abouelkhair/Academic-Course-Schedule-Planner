from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.app.services.gpa_service import GPAService


@pytest.fixture
def service():

    service = GPAService()

    service.completed_course_repository = Mock()

    service.completed_course_repository.get_active_grade_scales.return_value = [
        {
            "scale_id": 1,
            "scale_name": "Standard 4.0 Scale",
            "description": "Test grading scale"
        }
    ]

    service.completed_course_repository.get_grade_entries.return_value = [
        {
            "letter_grade": "A",
            "grade_points": Decimal("4.00")
        },
        {
            "letter_grade": "B",
            "grade_points": Decimal("3.00")
        },
        {
            "letter_grade": "C",
            "grade_points": Decimal("2.00")
        },
        {
            "letter_grade": "F",
            "grade_points": Decimal("0.00")
        }
    ]

    return service


@pytest.fixture
def grade_points():

    return {
        "A": Decimal("4.00"),
        "B": Decimal("3.00"),
        "C": Decimal("2.00"),
        "F": Decimal("0.00")
    }


def make_record(
    record_id,
    grade,
    credit_hours=3,
    term_id=1,
    course_id=1
):

    return {
        "completed_course_id": record_id,
        "course_id": course_id,
        "course_code": f"TEST{course_id}",
        "grade": grade,
        "credit_hours": credit_hours,
        "term_id": term_id,
        "term_name": f"Term {term_id}"
    }


def test_get_grading_scale(service):

    scale, error = service.get_grading_scale()

    assert error is None
    assert scale["scale_id"] == 1
    assert scale["grade_points"]["A"] == Decimal("4.00")


def test_no_active_grading_scale(service):

    service.completed_course_repository.get_active_grade_scales.return_value = []

    scale, error = service.get_grading_scale()

    assert scale is None
    assert error == "No active grading scale is configured."


def test_multiple_active_grading_scales(service):

    service.completed_course_repository.get_active_grade_scales.return_value = [
        {"scale_id": 1},
        {"scale_id": 2}
    ]

    scale, error = service.get_grading_scale()

    assert scale is None
    assert error == "Multiple active grading scales are configured."


def test_empty_grading_scale(service):

    service.completed_course_repository.get_grade_entries.return_value = []

    scale, error = service.get_grading_scale()

    assert scale is None
    assert error is not None


def test_equal_credit_gpa(service, grade_points):

    records = [
        make_record(1, "A"),
        make_record(2, "B")
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("3.50")
    assert result["total_credit_hours"] == 6


def test_weighted_gpa(service, grade_points):

    records = [
        make_record(1, "A", 4),
        make_record(2, "B", 2)
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("3.67")
    assert result["total_quality_points"] == Decimal("22.00")


def test_failed_course_included(service, grade_points):

    records = [
        make_record(1, "A"),
        make_record(2, "F")
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("2.00")
    assert result["included_courses"] == 2


def test_all_failed_courses(service, grade_points):

    records = [
        make_record(1, "F"),
        make_record(2, "F")
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("0.00")
    assert result["total_credit_hours"] == 6


def test_empty_academic_history(service, grade_points):

    result = service.calculate_gpa(
        [],
        grade_points
    )

    assert result["gpa"] is None
    assert result["total_credit_hours"] == 0


def test_unsupported_grade_excluded(service, grade_points):

    records = [
        make_record(1, "A"),
        make_record(2, "Z")
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("4.00")
    assert result["included_courses"] == 1
    assert len(result["excluded_courses"]) == 1


def test_missing_grade_excluded(service, grade_points):

    records = [
        make_record(1, None)
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] is None
    assert len(result["excluded_courses"]) == 1


def test_invalid_credit_hours(service, grade_points):

    records = [
        make_record(1, "A", 0)
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] is None
    assert len(result["excluded_courses"]) == 1


def test_grade_normalization(service, grade_points):

    records = [
        make_record(1, " a ")
    ]

    result = service.calculate_gpa(
        records,
        grade_points
    )

    assert result["gpa"] == Decimal("4.00")


def test_semester_gpa(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, "A", term_id=1),
        make_record(2, "B", term_id=1),
        make_record(3, "C", term_id=2)
    ]

    result = service.calculate_semester_gpa(1, 1)

    assert result["gpa"] == Decimal("3.50")
    assert result["term_id"] == 1
    assert result["included_courses"] == 2
    assert result["error"] is None


def test_semester_without_records(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, "A", term_id=1)
    ]

    result = service.calculate_semester_gpa(1, 2)

    assert result["gpa"] is None


def test_cumulative_gpa(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, "A", term_id=1),
        make_record(2, "B", term_id=2),
        make_record(3, "C", term_id=2)
    ]

    result = service.calculate_cumulative_gpa(1)

    assert result["gpa"] == Decimal("3.00")
    assert result["total_credit_hours"] == 9
    assert result["error"] is None


def test_repeated_course_gpa_policy(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, "F", term_id=1, course_id=1),
        make_record(2, "A", term_id=2, course_id=1)
    ]

    result = service.calculate_cumulative_gpa(1)

    assert result["gpa"] == Decimal("2.00")
    assert result["included_courses"] == 2
    assert result["repeat_course_policy"] == (
        "Include all graded attempts"
    )


def test_all_semester_gpas(service):

    service.completed_course_repository.find_by_student_id.return_value = [
        make_record(1, "A", term_id=1),
        make_record(2, "B", term_id=2)
    ]

    result = service.calculate_all_semester_gpas(1)

    semesters = {
        item["term_id"]: item["gpa"]
        for item in result["semesters"]
    }

    assert semesters[1] == Decimal("4.00")
    assert semesters[2] == Decimal("3.00")
    assert result["error"] is None


def test_cumulative_gpa_without_scale(service):

    service.completed_course_repository.find_by_student_id.return_value = []

    service.completed_course_repository.get_active_grade_scales.return_value = []

    result = service.calculate_cumulative_gpa(1)

    assert result["gpa"] is None
    assert result["error"] is not None