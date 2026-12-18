from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.app.services.gpa_service import GPAService
from src.app.services.progress_service import ProgressService
from src.app.services.prerequisite_service import PrerequisiteService
from src.app.services.prerequisite_summary_service import PrerequisiteSummaryService
from src.app.services.academic_record_service import AcademicRecordService


POINTS = {"A": Decimal("4"), "B": Decimal("3"), "F": Decimal("0"),
          "P": Decimal("0")}


def attempt(i, course, grade, term, credits=3, date=None):
    return {"completed_course_id": i, "course_id": course, "course_code": f"C{course}",
            "grade": grade, "term_id": term, "term_name": f"Term {term}",
            "credit_hours": credits, "start_date": date or f"2026-0{term}-01"}


@pytest.mark.parametrize("policy,expected,credits", [
    ("all_attempts", "2.33", 9),
    ("latest_attempt", "1.50", 6),
    ("best_attempt", "3.50", 6),
])
def test_repeat_policies(policy, expected, credits):
    records = [attempt(1, 1, "A", 1), attempt(2, 1, "F", 2),
               attempt(3, 2, "B", 2)]
    result = GPAService().calculate_gpa(records, POINTS, repeat_policy=policy)
    assert result["gpa"] == Decimal(expected)
    assert result["total_credit_hours"] == credits
    assert len(result["excluded_courses"]) == (0 if policy == "all_attempts" else 1)


def test_latest_uses_term_dates_not_numeric_term_id():
    values = [attempt(1, 1, "A", 9, date="2025-09-01"),
              attempt(2, 1, "B", 2, date="2026-02-01")]
    assert GPAService().calculate_gpa(values, POINTS, repeat_policy="latest_attempt")["gpa"] == 3


def test_excluded_or_ungraded_latest_attempt_does_not_replace_eligible_grade():
    records = [attempt(1, 1, "A", 1), attempt(2, 1, "P", 2), attempt(3, 1, None, 3)]
    result = GPAService().calculate_gpa(records, POINTS, {"P": False}, "latest_attempt")
    assert result["gpa"] == Decimal("4.00")
    assert len(result["excluded_courses"]) == 2
    assert any("grade-inclusion" in item["reason"] for item in result["excluded_courses"])
    assert any("Missing" in item["reason"] for item in result["excluded_courses"])


def test_all_excluded_has_no_gpa():
    result = GPAService().calculate_gpa([attempt(1, 1, "P", 1)], POINTS, {"P": False})
    assert result["gpa"] is None and result["total_credit_hours"] == 0


def test_semester_policy_does_not_replace_attempts_in_other_terms():
    service = GPAService()
    repo = Mock()
    service.completed_course_repository = repo
    repo.get_active_grade_scales.return_value = [
        {"scale_id": 1, "scale_name": "Test", "description": "", "repeat_policy": "best_attempt"}
    ]
    repo.get_grade_entries.return_value = [
        {"letter_grade": name, "grade_points": points, "include_in_gpa": name != "P",
         "earns_credit": name != "F"} for name, points in POINTS.items()
    ]
    repo.find_by_student_id.return_value = [attempt(1, 1, "A", 1), attempt(2, 1, "F", 2)]
    assert service.calculate_semester_gpa(1, 2)["gpa"] == 0
    assert service.calculate_cumulative_gpa(1)["gpa"] == 4


def test_progress_respects_configured_grade_flags():
    records = [
        {**attempt(1, 1, "P", 1), "configured_earns_credit": 1, "earned_credits": 3},
        {**attempt(2, 1, "A", 2), "configured_earns_credit": 1, "earned_credits": 3},
        {**attempt(3, 2, "W", 2), "configured_earns_credit": 0, "earned_credits": 0},
        {**attempt(4, 3, "Z", 2), "configured_earns_credit": None, "earned_credits": 3},
        {**attempt(5, 4, "W", 2), "configured_earns_credit": 0, "earned_credits": 3},
    ]
    result = ProgressService().calculate_credit_statistics(records)
    assert result["earned_credit_hours"] == 3
    assert result["failed_attempts"] == 1
    assert result["unverified_attempts"] == [4, 5]


@pytest.mark.parametrize("grade,flag,earned", [("P", 1, 3), ("W", 0, 0)])
def test_record_validation_uses_earned_credit_rule(grade, flag, earned):
    service = AcademicRecordService()
    service.completed_course_repository = Mock()
    service.completed_course_repository.find_course_by_id.return_value = {"credit_hours": 3}
    service.completed_course_repository.find_term_by_id.return_value = {"term_id": 1}
    service.completed_course_repository.attempt_exists.return_value = False
    service.gpa_service = Mock()
    service.gpa_service.get_grading_scale.return_value = (
        {"grade_points": {grade: Decimal("0")}, "earns_credit": {grade: flag}}, None
    )
    record, errors = service.validate_record(1, 1, 1, grade)
    assert not errors and record.earned_credits == earned


@pytest.mark.parametrize("grade,flag,expected", [("P", 1, True), ("W", 0, False)])
def test_prerequisite_eligibility_uses_configured_passing_rule(grade, flag, expected):
    courses, records = Mock(), Mock()
    courses.find_course_by_id.return_value = {"is_active": 1}
    courses.get_prerequisites.return_value = [{"prerequisite_course_id": 1,
        "course_code": "C1", "course_title": "Course", "minimum_grade": None}]
    records.find_by_student_id.return_value = [{**attempt(1, 1, grade, 1),
                                                "earned_credits": 3 if flag else 0}]
    records.get_active_grade_scales.return_value = [{"scale_id": 1}]
    records.get_grade_entries.return_value = [{"letter_grade": grade,
        "grade_points": Decimal("0"), "earns_credit": flag}]
    assert PrerequisiteService(courses, records).check_eligibility(1, 2)["eligible"] == expected


def test_prerequisite_summary_deduplicates_and_skips_passed_and_inactive_courses():
    requirements, eligibility = Mock(), Mock()
    requirements.find_courses_by_program_id.return_value = [
        {"course_id": i, "course_code": f"C{i}", "course_title": "Course", "is_active": i != 3}
        for i in (1, 2, 2, 3)
    ]
    eligibility.check_eligibility.return_value = {
        "status": "ineligible", "unsatisfied": [{"course_code": "C1"}], "unverified": []
    }
    result = PrerequisiteSummaryService(requirements, eligibility).summarize(
        7, 1, [{**attempt(1, 1, "A", 1), "earned_credits": 3}]
    )
    assert [row["course_code"] for row in result["courses"]] == ["C2"]
    eligibility.check_eligibility.assert_called_once_with(7, 2)


def test_term_selection_validates_before_calculation():
    service = AcademicRecordService()
    service.completed_course_repository = Mock()
    service.completed_course_repository.get_academic_terms.return_value = [
        {"term_id": 1, "term_name": "Term 1"}
    ]
    service.gpa_service = Mock()
    assert service.get_semester_selection(1, "99")["error"]
    service.gpa_service.calculate_semester_gpa.assert_not_called()
    selection = service.get_semester_selection(1, "1")
    assert selection["selected_term"]["term_id"] == 1
    service.gpa_service.calculate_semester_gpa.assert_called_once_with(1, 1)
