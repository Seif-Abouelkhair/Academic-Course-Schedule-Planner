# FR-15: Review flags for reopened plans

from datetime import datetime

import pytest

from src.app.models.section import Section
from src.app.services.plan_review_service import PlanReviewService


def planned_row(**overrides):

    row = {
        "section_id": 1,
        "course_id": 4,
        "term_id": 3,
        "section_number": "01",
        "course_code": "CSAI203",
        "course_title": "Software Engineering",
        "credit_hours": 3,
        "capacity": 40,
        "available_seats": 24,
        "is_active": 1,
        "course_is_active": 1,
        "reviewed_at": datetime(2026, 12, 1),
        "reviewed_capacity": 40,
        "reviewed_available_seats": 24,
        "reviewed_meetings": "Sunday 09:00-10:30 (Room 101)",
        "current_meetings": "Sunday 09:00-10:30 (Room 101)"
    }

    row.update(overrides)

    return row


def review(**overrides):

    row = planned_row(**overrides)

    return PlanReviewService().review_plan([Section.from_dict(row)], [row])


def test_unchanged_section_is_not_flagged():

    result = review()

    assert result["flagged"] == []
    assert result["flagged_section_ids"] == set()
    assert result["has_changes"] is False


@pytest.mark.parametrize("change, message", [
    ({"available_seats": 2}, "Available seats changed from 24 to 2."),
    ({"available_seats": 30}, "Available seats changed from 24 to 30."),
    ({"capacity": 30}, "Total capacity changed from 40 to 30."),
    (
        {"current_meetings": "Monday 09:00-10:30 (Room 101)"},
        "to Monday 09:00-10:30 (Room 101)."
    ),
    ({"current_meetings": ""}, "to not available.")
])
def test_changes_since_the_last_save_are_flagged(change, message):

    result = review(**change)

    issue, = result["flagged"][0]["issues"]

    assert issue["type"] == "changed"
    assert message in issue["message"]
    assert result["flagged_section_ids"] == {1}
    assert result["has_changes"] is True


@pytest.mark.parametrize("change, message", [
    ({"is_active": 0}, "no longer active"),
    ({"course_is_active": 0}, "not currently offered"),
    (
        {"available_seats": 0, "reviewed_available_seats": 0},
        "no available seats"
    ),
    (
        {"available_seats": None, "reviewed_available_seats": None},
        "not confirmed"
    )
])
def test_unavailable_section_stays_flagged_after_saving(change, message):

    result = review(**change)

    issue, = result["flagged"][0]["issues"]

    assert issue["type"] == "unavailable"
    assert message in issue["message"]
    assert result["has_changes"] is False


def test_several_changes_are_all_reported():

    result = review(capacity=30, available_seats=0)

    assert [issue["type"] for issue in result["flagged"][0]["issues"]] == [
        "unavailable", "changed", "changed"
    ]


def test_plan_without_a_baseline_reports_only_current_problems():

    old_plan = {
        "reviewed_at": None,
        "reviewed_capacity": None,
        "reviewed_available_seats": None,
        "reviewed_meetings": None
    }

    assert review(**old_plan)["flagged"] == []
    assert review(**old_plan, is_active=0)["has_changes"] is False
    assert len(review(**old_plan, is_active=0)["flagged"]) == 1
