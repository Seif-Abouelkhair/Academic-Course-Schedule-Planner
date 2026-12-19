"""FR-26: Unit tests for HypotheticalGPAService (no database).

The real GPAService is used with an in-memory repository, so these tests
also confirm that the existing GPA rules are reused rather than copied.
"""

from datetime import date
from decimal import Decimal

import pytest

from src.app.services.gpa_service import GPAService
from src.app.services.hypothetical_gpa_service import HypotheticalGPAService


STUDENT_ID = 2
PLAN_ID = 3
FALL_2026 = 3

SCALE = [
    ("A", "4.00", True), ("A-", "3.70", True), ("B+", "3.30", True),
    ("B", "3.00", True), ("C", "2.00", True), ("F", "0.00", True),
    ("P", "0.00", False),
]


def completed(record_id, course_id, code, term_id, start, grade, credits=3):

    return {
        "completed_course_id": record_id,
        "student_id": STUDENT_ID,
        "course_id": course_id,
        "term_id": term_id,
        "grade": grade,
        "earned_credits": credits,
        "course_code": code,
        "course_title": code,
        "credit_hours": credits,
        "term_name": f"Term {term_id}",
        "start_date": start,
        "end_date": None,
    }


# Eyad's seeded record: CGPA (3.3 + 4 + 3 + 3.3 + 3.7) / 5 = 3.46
EYAD_RECORDS = [
    completed(7, 1, "CSAI101", 1, date(2025, 9, 21), "B+"),
    completed(8, 6, "MATH101", 1, date(2025, 9, 21), "A"),
    completed(9, 7, "MATH102", 1, date(2025, 9, 21), "B"),
    completed(10, 2, "CSAI102", 2, date(2026, 2, 8), "B+"),
    completed(11, 8, "MATH201", 2, date(2026, 2, 8), "A-"),
]


class ReadOnlyCompletedCourseRepository:
    """Exposes only read methods; any write attempt fails the test."""

    def __init__(self, records, policy="all_attempts", scales=True):
        self.records = records
        self.policy = policy
        self.scales = scales

    def find_by_student_id(self, student_id):
        return [dict(r) for r in self.records if r["student_id"] == student_id]

    def get_active_grade_scales(self, lock=False):
        if not self.scales:
            return []
        return [{"scale_id": 1, "scale_name": "Standard 4.0 Scale",
                 "description": "", "repeat_policy": self.policy}]

    def get_grade_entries(self, scale_id, lock=False):
        return [{"letter_grade": g, "grade_points": Decimal(p),
                 "include_in_gpa": inc, "earns_credit": g != "F"}
                for g, p, inc in SCALE]

    def __getattr__(self, name):
        raise AssertionError(f"Unexpected repository call: {name}")


class FakePlanRepository:

    def __init__(self, planned):
        self.planned = planned

    def find_by_student_id(self, student_id):
        return [{"plan_id": PLAN_ID, "plan_name": "Main", "term_name": "Fall 2026"}]

    def find_by_id(self, plan_id, student_id):
        if (plan_id, student_id) == (PLAN_ID, STUDENT_ID):
            return {"plan_id": PLAN_ID, "student_id": STUDENT_ID,
                    "term_id": FALL_2026, "plan_name": "Main", "term_name": "Fall 2026"}
        return None

    def find_term_by_id(self, term_id):
        return {"term_id": FALL_2026, "term_name": "Fall 2026",
                "start_date": date(2026, 9, 20), "end_date": date(2027, 1, 15)}

    def get_planned_sections(self, plan_id, student_id):
        return list(self.planned)


def planned(course_id, code, credits=3):

    return {"section_id": course_id * 10, "course_id": course_id,
            "course_code": code, "course_title": f"{code} title",
            "credit_hours": credits, "section_number": "01"}


EYAD_PLAN = [planned(4, "CSAI203"), planned(9, "MATH303"), planned(12, "DSAI302")]


def build_service(records=EYAD_RECORDS, plan=EYAD_PLAN, **repository_options):

    gpa_service = GPAService()
    gpa_service.completed_course_repository = ReadOnlyCompletedCourseRepository(
        records, **repository_options
    )

    return HypotheticalGPAService(
        gpa_service=gpa_service,
        plan_repository=FakePlanRepository(plan)
    )


def test_projected_gpa_uses_existing_grading_policy():

    result = build_service().calculate(
        STUDENT_ID, PLAN_ID, {"grade_4": "A", "grade_9": "A", "grade_12": "A"}
    )

    assert result["errors"] == []
    assert result["current"]["gpa"] == Decimal("3.46")
    # Quality points: 51.9 recorded + 36.0 hypothetical = 87.9 / 24 = 3.6625
    assert result["projected"]["gpa"] == Decimal("3.66")
    assert result["term"]["gpa"] == Decimal("4.00")
    assert result["change"] == Decimal("0.20")
    assert result["projected"]["total_credit_hours"] == 24


def test_matches_gpa_service_for_the_same_records():

    service = build_service()
    result = service.calculate(STUDENT_ID, PLAN_ID, {"grade_4": "B"})

    expected = service.gpa_service.calculate_cumulative_gpa(STUDENT_ID)

    assert result["current"]["gpa"] == expected["gpa"]


def test_blank_grades_are_not_counted():

    result = build_service().calculate(
        STUDENT_ID, PLAN_ID, {"grade_4": "C", "grade_9": "", "grade_12": "  "}
    )

    # Quality points: 51.9 recorded + 6.0 for C = 57.9 over 18 hours = 3.2167
    assert result["projected"]["total_credit_hours"] == 18
    assert result["projected"]["gpa"] == Decimal("3.22")
    assert [entry["course_code"] for entry in result["entered"]] == ["CSAI203"]


def test_grades_are_case_insensitive():

    result = build_service().calculate(STUDENT_ID, PLAN_ID, {"grade_4": " a- "})

    assert result["errors"] == []
    assert result["entered"][0]["grade"] == "A-"


def test_unknown_grade_is_rejected_without_a_result():

    result = build_service().calculate(STUDENT_ID, PLAN_ID, {"grade_4": "Z"})

    assert result["errors"] == [
        "\"Z\" is not a grade in the active grading scale (CSAI203)."
    ]
    assert result["projected"] is None


def test_at_least_one_grade_is_required():

    result = build_service().calculate(STUDENT_ID, PLAN_ID, {})

    assert result["errors"] == [
        "Enter at least one hypothetical grade to estimate your GPA."
    ]


def test_grades_for_courses_outside_the_plan_are_ignored():

    result = build_service().calculate(
        STUDENT_ID, PLAN_ID, {"grade_4": "A", "grade_999": "F", "grade_1": "F"}
    )

    assert [entry["course_id"] for entry in result["entered"]] == [4]
    assert result["projected"]["total_credit_hours"] == 18


def test_other_students_plan_is_refused():

    result = build_service().calculate(STUDENT_ID + 1, PLAN_ID, {"grade_4": "A"})

    assert result["errors"] == ["Semester plan not found."]
    assert build_service().get_planned_courses(STUDENT_ID, "abc") is None


def test_grade_excluded_from_gpa_by_policy_is_not_counted():

    result = build_service().calculate(STUDENT_ID, PLAN_ID, {"grade_4": "P"})

    assert result["projected"]["gpa"] == Decimal("3.46")
    assert result["projected"]["excluded_courses"][0]["reason"] == (
        "Excluded by the configured grade-inclusion policy."
    )


def test_latest_attempt_policy_replaces_an_earlier_failed_attempt():

    records = [
        completed(1, 4, "CSAI203", 2, date(2026, 2, 8), "F"),
        completed(2, 1, "CSAI101", 1, date(2025, 9, 21), "A"),
    ]

    result = build_service(records=records, policy="latest_attempt").calculate(
        STUDENT_ID, PLAN_ID, {"grade_4": "A"}
    )

    assert result["current"]["gpa"] == Decimal("2.00")
    assert result["projected"]["gpa"] == Decimal("4.00")
    assert result["repeat_course_policy"] == GPAService.REPEAT_POLICIES["latest_attempt"]


def test_all_attempts_policy_keeps_the_earlier_attempt():

    records = [completed(1, 4, "CSAI203", 2, date(2026, 2, 8), "F")]

    result = build_service(records=records).calculate(
        STUDENT_ID, PLAN_ID, {"grade_4": "A"}
    )

    assert result["projected"]["gpa"] == Decimal("2.00")


def test_course_already_recorded_in_the_plan_term_is_not_offered():

    records = EYAD_RECORDS + [completed(20, 9, "MATH303", FALL_2026, date(2026, 9, 20), "B")]

    _, _, courses = build_service(records=records).get_planned_courses(STUDENT_ID, PLAN_ID)

    assert [course["course_code"] for course in courses] == ["CSAI203", "DSAI302"]


def test_missing_grading_scale_is_reported():

    result = build_service(scales=False).calculate(STUDENT_ID, PLAN_ID, {"grade_4": "A"})

    assert result["errors"] == ["No active grading scale is configured."]


def test_student_without_records_gets_projection_only():

    result = build_service(records=[]).calculate(STUDENT_ID, PLAN_ID, {"grade_4": "B+"})

    assert result["current"]["gpa"] is None
    assert result["projected"]["gpa"] == Decimal("3.30")
    assert result["change"] is None


def test_grade_options_are_listed_best_first():

    options, error = build_service().get_grade_options()

    assert error is None
    assert options[0]["grade"] == "A"
    assert options[-1]["points"] == Decimal("0.00")


def test_calculation_never_writes_records():

    service = build_service()
    before = list(service.gpa_service.completed_course_repository.records)

    service.calculate(STUDENT_ID, PLAN_ID, {"grade_4": "A", "grade_9": "F"})

    # ReadOnlyCompletedCourseRepository raises on any non-read method.
    assert service.gpa_service.completed_course_repository.records == before
