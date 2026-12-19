"""FR-25: Unit tests for PlanComparisonService (no database)."""

import pytest

from src.app.services.plan_comparison_service import (
    AVAILABLE,
    DIFFERENT_SECTION,
    FULL,
    INACTIVE,
    ONLY_FIRST,
    ONLY_SECOND,
    SAME_SECTION,
    UNCONFIRMED,
    PlanComparisonService
)
from src.app.services.schedule_service import ScheduleService


STUDENT_ID = 1


def row(section_id, course_id, code, number="01", seats=20, active=1,
        course_active=1, credits=3, term_id=3):

    return {
        "section_id": section_id,
        "course_id": course_id,
        "term_id": term_id,
        "section_number": number,
        "instructor": None,
        "capacity": 40,
        "available_seats": seats,
        "is_active": active,
        "course_code": code,
        "course_title": f"{code} title",
        "credit_hours": credits,
        "course_is_active": course_active,
    }


class FakePlanRepository:

    def __init__(self, plans, planned):
        self.plans = plans
        self.planned = planned

    def find_by_id(self, plan_id, student_id):
        plan = self.plans.get(plan_id)
        if plan and plan["student_id"] == student_id:
            return plan
        return None

    def get_planned_sections(self, plan_id, student_id):
        return list(self.planned.get(plan_id, []))

    def find_by_student_id(self, student_id):
        return [p for p in self.plans.values() if p["student_id"] == student_id]


class FakeSectionRepository:

    def __init__(self, meetings):
        self.meetings = meetings

    def get_meeting_times(self, section_ids):
        return [m for m in self.meetings if m["section_id"] in section_ids]


def meeting(section_id, day, start, end):

    return {
        "meeting_id": section_id * 10 + len(day),
        "section_id": section_id,
        "day_of_week": day,
        "start_time": start,
        "end_time": end,
        "location": None,
    }


def plan(plan_id, name, student_id=STUDENT_ID, term_id=3):

    return {
        "plan_id": plan_id,
        "student_id": student_id,
        "term_id": term_id,
        "plan_name": name,
        "term_name": f"Term {term_id}",
    }


@pytest.fixture
def service():

    plans = {
        1: plan(1, "Main"),
        2: plan(2, "Alternative"),
        3: plan(3, "Someone else", student_id=2),
        4: plan(4, "Spring", term_id=4),
    }

    planned = {
        1: [row(1, 4, "CSAI203"), row(5, 9, "MATH303"), row(7, 10, "DSAI301")],
        2: [
            row(2, 4, "CSAI203", "02"),
            row(5, 9, "MATH303"),
            row(4, 5, "CSAI204", "02", seats=0),
            row(8, 11, "DSAI308", "02", seats=None),
        ],
        4: [row(9, 12, "DSAI302", active=0, term_id=4)],
    }

    meetings = [
        meeting(1, "Sunday", "09:00:00", "10:30:00"),
        meeting(5, "Sunday", "12:00:00", "13:30:00"),
        meeting(7, "Sunday", "14:00:00", "15:30:00"),
        meeting(2, "Monday", "11:00:00", "12:30:00"),
        meeting(4, "Monday", "09:00:00", "10:30:00"),
        # Overlaps section 2 on Monday 11:30-12:30.
        meeting(8, "Monday", "11:30:00", "13:00:00"),
    ]

    return PlanComparisonService(
        plan_repository=FakePlanRepository(plans, planned),
        schedule_service=ScheduleService(FakeSectionRepository(meetings))
    )


@pytest.mark.parametrize("first, second, message", [
    (None, "2", "Please select two semester plans to compare."),
    ("", "", "Please select two semester plans to compare."),
    ("abc", "2", "Please select two semester plans to compare."),
    ("-1", "2", "Please select two semester plans to compare."),
    ("2", "2", "Please select two different semester plans."),
])
def test_invalid_selection_is_rejected(first, second, message):

    _, _, errors = PlanComparisonService.validate_selection(first, second)

    assert errors == [message]


def test_valid_selection_is_parsed():

    assert PlanComparisonService.validate_selection(" 1 ", "2") == (1, 2, [])


def test_comparison_lists_courses_sections_and_differences(service):

    result = service.compare(STUDENT_ID, 1, 2)

    statuses = {row["course_code"]: row["status"] for row in result["differences"]["rows"]}

    assert statuses == {
        "CSAI203": DIFFERENT_SECTION,
        "CSAI204": ONLY_SECOND,
        "DSAI301": ONLY_FIRST,
        "DSAI308": ONLY_SECOND,
        "MATH303": SAME_SECTION,
    }
    assert result["differences"]["has_differences"] is True
    assert [r["course_code"] for r in result["differences"]["rows"]] == sorted(statuses)


def test_comparison_totals_credit_hours(service):

    result = service.compare(STUDENT_ID, 1, 2)

    assert result["first"]["total_credit_hours"] == 9
    assert result["second"]["total_credit_hours"] == 12
    assert result["credit_difference"] == 3
    assert result["same_term"] is True


def test_comparison_reports_schedule_conflicts_per_plan(service):

    result = service.compare(STUDENT_ID, 1, 2)

    assert result["first"]["analysis"]["conflicts"] == []
    assert result["first"]["analysis"]["status"] == "conflict_free"
    assert len(result["second"]["analysis"]["conflicts"]) == 1
    assert result["second"]["analysis"]["conflicting_section_ids"] == {2, 8}


def test_comparison_reports_section_availability(service):

    result = service.compare(STUDENT_ID, 1, 2)
    availability = result["second"]["availability"]

    assert availability[2]["status"] == AVAILABLE
    assert availability[4]["status"] == FULL
    assert availability[8]["status"] == UNCONFIRMED
    assert result["second"]["unavailable_count"] == 2

    inactive = service.compare(STUDENT_ID, 1, 4)["second"]["availability"][9]
    assert inactive["status"] == INACTIVE


def test_plans_for_different_terms_are_flagged(service):

    assert service.compare(STUDENT_ID, 1, 4)["same_term"] is False


def test_other_students_plan_cannot_be_compared(service):

    assert service.compare(STUDENT_ID, 1, 3) is None
    assert service.compare(STUDENT_ID, 3, 1) is None
    assert service.compare(STUDENT_ID, 1, 999) is None


def test_identical_plans_have_no_differences(service):

    sections = service.compare(STUDENT_ID, 1, 2)["first"]["sections"]

    differences = PlanComparisonService.compare_sections(sections, sections)

    assert differences["has_differences"] is False
    assert len(differences["same_section"]) == 3
