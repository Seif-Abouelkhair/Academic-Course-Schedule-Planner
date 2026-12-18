# FR-21: Dashboard figures

from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from src.app.services.dashboard_service import DashboardService


def semester(term_id, name, gpa):

    return {
        "term_id": term_id,
        "term_name": name,
        "gpa": gpa,
        "total_credit_hours": 0 if gpa is None else 3,
        "excluded_courses": []
    }


def record(term_id, start, earned=3):

    return {
        "term_id": term_id, "start_date": start, "earned_credits": earned
    }


@pytest.fixture
def service():

    records = Mock()

    records.get_academic_summary.return_value = {
        "records": [
            record(2, date(2026, 2, 8)),
            record(1, date(2025, 9, 21)),
            record(1, date(2025, 9, 21), earned=0)
        ],
        "cumulative_gpa": {"gpa": Decimal("3.00"), "error": None},
        "semester_gpas": {
            "error": None,
            "semesters": [
                semester(2, "Spring 2026", Decimal("3.00")),
                semester(1, "Fall 2025", Decimal("2.00"))
            ]
        },
        "progress": {"earned_credit_hours": 6}
    }
    records.gpa_service.get_grading_scale.return_value = (
        {"grade_points": {"A": Decimal("4.00"), "F": Decimal("0")}}, None
    )

    plans = Mock()
    plans.get_available_terms.return_value = [
        {"term_id": 3}, {"term_id": 4}
    ]
    plans.get_plans.return_value = []
    plans.get_plan_details.side_effect = lambda student_id, plan_id: {
        "plan": {"plan_id": plan_id},
        "sections": [1, 2],
        "total_credit_hours": 6,
        "analysis": {"status": "conflict_free", "conflicts": []},
        "review": {"flagged": ["one"]}
    }

    return DashboardService(records, Mock(), plans)


def plan(plan_id, term_id, preferred=False):

    return {
        "plan_id": plan_id, "term_id": term_id, "is_preferred": preferred
    }


def test_gpa_trend_is_chronological(service):

    dashboard = service.get_dashboard(1)
    trend = dashboard["gpa_trend"]

    assert [item["term_name"] for item in trend["semesters"]] == [
        "Fall 2025", "Spring 2026"
    ]
    assert [item["bar_percentage"] for item in trend["semesters"]] == [50, 75]
    assert [item["passed_courses"] for item in trend["semesters"]] == [1, 1]
    assert trend["cumulative_percentage"] == 75
    assert dashboard["latest_semester"]["term_name"] == "Spring 2026"


def test_bars_follow_the_configured_scale(service):

    service.record_service.gpa_service.get_grading_scale.return_value = (
        {"grade_points": {"A": Decimal("5.00")}}, None
    )

    trend = service.get_dashboard(1)["gpa_trend"]

    assert trend["maximum"] == 5
    assert trend["semesters"][0]["bar_percentage"] == 40


def test_semester_without_grades_has_no_bar(service):

    summary = service.record_service.get_academic_summary.return_value
    summary["semester_gpas"]["semesters"] = [semester(1, "Fall 2025", None)]
    summary["cumulative_gpa"]["gpa"] = None

    trend = service.get_dashboard(1)["gpa_trend"]

    assert trend["semesters"][0]["bar_percentage"] is None
    assert trend["cumulative_percentage"] is None


def test_missing_grading_scale_is_explained(service):

    summary = service.record_service.get_academic_summary.return_value
    summary["semester_gpas"] = {"error": "No scale.", "semesters": []}

    dashboard = service.get_dashboard(1)

    assert dashboard["gpa_trend"]["error"] == "No scale."
    assert dashboard["latest_semester"] is None


@pytest.mark.parametrize("plans, expected", [
    # The preferred plan wins within a term.
    ([plan(1, 3), plan(2, 3, True)], 2),
    # The nearest term wins over a preferred plan in a later term.
    ([plan(5, 4, True), plan(6, 3)], 6),
    # Ended terms are ignored.
    ([plan(7, 1, True), plan(8, 4)], 8)
])
def test_current_plan_selection(service, plans, expected):

    service.plan_service.get_plans.return_value = plans

    current = service.get_current_plan(1)

    assert current["plan"]["plan_id"] == expected
    assert current["section_count"] == 2
    assert current["review_count"] == 1


def test_no_current_plan(service):

    assert service.get_current_plan(1) is None

    service.plan_service.get_plans.return_value = [plan(7, 1, True)]

    assert service.get_current_plan(1) is None
