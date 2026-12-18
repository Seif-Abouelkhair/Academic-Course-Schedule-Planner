# FR-22: Graduation progress

from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.app.services.graduation_service import GraduationService


COURSES = {
    1: ("CSAI101", 3), 2: ("CSAI102", 3), 3: ("CSAI201", 3),
    6: ("MATH101", 3), 10: ("DSAI301", 3)
}


def record(course_id, grade="A", earned=3, term_id=1):

    code, credits = COURSES[course_id]

    return {
        "completed_course_id": course_id * 10 + term_id,
        "course_id": course_id,
        "term_id": term_id,
        "course_code": code,
        "course_title": f"{code} Title",
        "credit_hours": credits,
        "grade": grade,
        "earned_credits": earned
    }


def linked(requirement_id, course_id):

    code, credits = COURSES[course_id]

    return {
        "requirement_id": requirement_id,
        "course_id": course_id,
        "course_code": code,
        "course_title": f"{code} Title",
        "credit_hours": credits,
        "is_active": 1
    }


@pytest.fixture
def service():

    requirements = Mock()
    records = Mock()

    requirements.find_by_program_id.return_value = [
        {
            "requirement_id": 1,
            "requirement_name": "Core",
            "required_credit_hours": 6
        },
        {
            "requirement_id": 2,
            "requirement_name": "Mathematics",
            "required_credit_hours": 6
        }
    ]

    requirements.find_courses_by_program_id.return_value = [
        linked(1, 1), linked(1, 2), linked(1, 3), linked(2, 6)
    ]

    records.get_program_requirements.return_value = {
        "program_id": 1,
        "program_name": "DSAI",
        "required_credit_hours": 12
    }
    records.find_by_student_id.return_value = []

    service = GraduationService(
        requirement_repository=requirements,
        completed_course_repository=records
    )

    service.progress_service.completed_course_repository = records

    return service


def run(service, *records):

    service.completed_course_repository.find_by_student_id.return_value = (
        list(records)
    )

    return service.get_graduation_progress(1)


def codes(courses):

    return [course["course_code"] for course in courses]


def test_no_records(service):

    result = run(service)
    core = result["requirements"][0]

    assert core["status"] == "not_started"
    assert core["remaining_credit_hours"] == 6
    assert codes(core["remaining_courses"]) == [
        "CSAI101", "CSAI102", "CSAI201"
    ]
    assert result["completed_requirements"] == 0


def test_partial_requirement(service):

    core = run(service, record(1))["requirements"][0]

    assert core["status"] == "in_progress"
    assert core["earned_credit_hours"] == 3
    assert core["remaining_credit_hours"] == 3
    assert core["progress_percentage"] == Decimal("50.00")
    assert codes(core["completed_courses"]) == ["CSAI101"]
    assert codes(core["remaining_courses"]) == ["CSAI102", "CSAI201"]


def test_completed_requirement_needs_no_more_courses(service):

    result = run(service, record(1), record(2))
    core = result["requirements"][0]

    assert core["status"] == "completed"
    assert core["remaining_courses"] == []
    assert result["completed_requirements"] == 1


def test_extra_credits_do_not_fill_another_requirement(service):

    result = run(service, record(1), record(2), record(3))
    core, mathematics = result["requirements"]

    assert core["earned_credit_hours"] == 6
    assert core["progress_percentage"] == Decimal("100.00")
    assert mathematics["earned_credit_hours"] == 0
    assert result["progress"]["earned_credit_hours"] == 9


def test_failed_course_earns_nothing(service):

    core = run(service, record(1, "F", 0))["requirements"][0]

    assert core["earned_credit_hours"] == 0
    assert core["remaining_courses"][0]["status"] == "failed"


def test_failed_then_passed_course_counts_once(service):

    result = run(service, record(1, "F", 0, 1), record(1, "B", 3, 2))

    assert result["requirements"][0]["earned_credit_hours"] == 3
    assert result["progress"]["earned_credit_hours"] == 3


def test_repeated_pass_counts_once(service):

    core = run(
        service, record(1, "C", 3, 1), record(1, "A", 3, 2)
    )["requirements"][0]

    assert core["earned_credit_hours"] == 3
    assert codes(core["completed_courses"]) == ["CSAI101"]


def test_unverified_record_is_reported_not_counted(service):

    result = run(service, record(1, "", 3))

    assert result["requirements"][0]["earned_credit_hours"] == 0
    assert (
        result["requirements"][0]["remaining_courses"][0]["status"]
        == "unverified"
    )
    assert any("could not be verified" in w for w in result["warnings"])


def test_short_course_list_is_reported(service):

    result = run(service, record(6))
    mathematics = result["requirements"][1]

    # The only listed course is passed, but 3 credits are unlisted.
    assert mathematics["status"] == "in_progress"
    assert mathematics["unlisted_credit_hours"] == 3
    assert any(
        "Mathematics" in w and "partially available" in w
        for w in result["warnings"]
    )


def test_requirement_without_courses_is_not_configured(service):

    service.requirement_repository.find_courses_by_program_id \
        .return_value = [linked(1, 1)]

    assert run(service)["requirements"][1]["status"] == "not_configured"


def test_program_without_requirements_still_shows_credits(service):

    service.requirement_repository.find_by_program_id.return_value = []
    service.requirement_repository.find_courses_by_program_id \
        .return_value = []

    result = run(service, record(1))

    assert result["requirements"] == []
    assert result["progress"]["earned_credit_hours"] == 3
    assert "No degree requirements are configured" in result["warnings"][0]


def test_unlinked_passed_courses_are_listed(service):

    result = run(service, record(10))

    assert codes(result["unlinked_courses"]) == ["DSAI301"]
    assert codes(run(service, record(10, "F", 0))["unlinked_courses"]) == []


def test_shared_course_and_total_mismatch_are_reported(service):

    service.requirement_repository.find_courses_by_program_id \
        .return_value.append(linked(2, 1))
    service.completed_course_repository.get_program_requirements \
        .return_value["required_credit_hours"] = 20

    warnings = " ".join(run(service)["warnings"])

    assert "more than one requirement" in warnings
    assert "add up to 12 credit hours" in warnings


def test_missing_program(service):

    service.completed_course_repository.get_program_requirements \
        .return_value = None

    result = run(service)

    assert "unavailable" in result["error"]
    assert "not an official graduation decision" in result["disclaimer"]
