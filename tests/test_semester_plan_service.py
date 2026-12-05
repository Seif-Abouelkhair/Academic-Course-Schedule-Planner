from datetime import date
from unittest.mock import Mock, patch

import pytest

from mysql.connector.errors import IntegrityError, DatabaseError

from src.app.services.schedule_service import ScheduleService
from src.app.services.semester_plan_service import (
    SemesterPlanService,
    PrerequisiteChecker,
    normalize_eligibility,
    ELIGIBLE,
    INELIGIBLE,
    REQUIRES_CONFIRMATION
)


STUDENT_ID = 2
PLAN_ID = 3

PLAN = {
    "plan_id": PLAN_ID,
    "student_id": STUDENT_ID,
    "term_id": 3,
    "plan_name": "Main Plan",
    "is_preferred": 0,
    "term_name": "Fall 2026"
}


def section_row(section_id, course_id, code, term_id=3, **overrides):

    row = {
        "section_id": section_id,
        "course_id": course_id,
        "term_id": term_id,
        "section_number": f"{section_id:02d}",
        "course_code": code,
        "course_title": f"{code} Title",
        "credit_hours": 3,
        "capacity": 40,
        "available_seats": 10,
        "instructor": "Dr. Test",
        "is_active": 1,
        "course_is_active": 1,
        "term_name": "Fall 2026"
    }

    row.update(overrides)

    return row


SECTIONS = {
    1: section_row(1, 4, "CSAI203"),
    2: section_row(2, 4, "CSAI203"),
    3: section_row(3, 5, "CSAI204"),
    12: section_row(12, 3, "CSAI201"),
    30: section_row(30, 6, "MATH101", term_id=4),
    40: section_row(40, 7, "MATH102", is_active=0),
    41: section_row(41, 8, "MATH201", available_seats=0),
    42: section_row(42, 9, "MATH303", available_seats=None),
    43: section_row(43, 10, "DSAI301"),
    44: section_row(44, 11, "DSAI302", course_is_active=0)
}


def meeting(section_id, day, start, end):

    return {
        "section_id": section_id,
        "day_of_week": day,
        "start_time": start,
        "end_time": end,
        "location": "Room"
    }


MEETINGS = [
    meeting(1, "Sunday", "09:00", "10:30"),
    meeting(2, "Monday", "11:00", "12:30"),
    meeting(3, "Sunday", "10:00", "11:30"),
    meeting(12, "Thursday", "12:30", "15:30"),
    meeting(41, "Monday", "08:00", "09:00"),
    meeting(42, "Wednesday", "08:00", "09:00")
    # Section 43 deliberately has no meeting times.
]


@pytest.fixture
def service():

    plan_repository = Mock()
    section_repository = Mock()
    checker = Mock()

    plan_repository.find_by_id.return_value = dict(PLAN)
    plan_repository.get_planned_sections.return_value = [SECTIONS[1]]
    plan_repository.add_section.return_value = 1
    plan_repository.remove_section.return_value = 1
    plan_repository.replace_section.return_value = True
    plan_repository.plan_name_exists.return_value = False
    plan_repository.create.return_value = 10
    plan_repository.find_term_by_id.return_value = {
        "term_id": 3,
        "term_name": "Fall 2026",
        "start_date": date(2026, 9, 20),
        "end_date": date(2027, 1, 15)
    }

    section_repository.find_by_id.side_effect = SECTIONS.get
    section_repository.get_meeting_times.side_effect = lambda ids: [
        item for item in MEETINGS if item["section_id"] in ids
    ]
    section_repository.find_active_by_term.return_value = [
        SECTIONS[1], SECTIONS[2], SECTIONS[3], SECTIONS[12]
    ]

    checker.check.return_value = {
        "status": ELIGIBLE,
        "unmet": [],
        "reasons": []
    }

    service = SemesterPlanService(
        plan_repository=plan_repository,
        section_repository=section_repository,
        schedule_service=ScheduleService(section_repository),
        prerequisite_checker=checker
    )

    service._today = lambda: date(2026, 12, 5)

    return service


# ----------------------------------------------------------------------
# FR-09: Create semester plan
# ----------------------------------------------------------------------

def test_create_plan_success(service):

    success, messages, plan_id = service.create_plan(
        STUDENT_ID, "3", "  Morning Plan  ", ""
    )

    assert success is True
    assert plan_id == 10

    plan = service.plan_repository.create.call_args.args[0]

    assert plan.student_id == STUDENT_ID
    assert plan.term_id == 3
    assert plan.plan_name == "Morning Plan"
    assert plan.is_preferred is False


def test_create_preferred_plan(service):

    success, messages, _ = service.create_plan(
        STUDENT_ID, "3", "Main", "1"
    )

    assert success is True
    assert service.plan_repository.create.call_args.args[0].is_preferred
    assert "preferred" in messages[0]


@pytest.mark.parametrize(
    "term_id, name, expected",
    [
        ("", "Plan", "Please select an academic term."),
        ("abc", "Plan", "Please select an academic term."),
        ("3", "   ", "Please enter a plan name."),
        ("3", "x" * 101, "Plan name must not exceed 100 characters.")
    ]
)
def test_create_plan_input_validation(service, term_id, name, expected):

    success, messages, _ = service.create_plan(
        STUDENT_ID, term_id, name, ""
    )

    assert success is False
    assert expected in messages
    service.plan_repository.create.assert_not_called()


def test_create_plan_rejects_unknown_term(service):

    service.plan_repository.find_term_by_id.return_value = None

    success, messages, _ = service.create_plan(STUDENT_ID, "99", "P", "")

    assert success is False
    assert "not available" in messages[0]


def test_create_plan_rejects_ended_term(service):

    service.plan_repository.find_term_by_id.return_value = {
        "term_id": 1,
        "term_name": "Fall 2025",
        "start_date": date(2025, 9, 21),
        "end_date": date(2026, 1, 15)
    }

    success, messages, _ = service.create_plan(STUDENT_ID, "1", "P", "")

    assert success is False
    service.plan_repository.create.assert_not_called()


def test_create_plan_rejects_duplicate_name(service):

    service.plan_repository.plan_name_exists.return_value = True

    success, messages, _ = service.create_plan(
        STUDENT_ID, "3", "Main Plan", ""
    )

    assert success is False
    assert "already have a plan named" in messages[0]
    service.plan_repository.create.assert_not_called()


def test_create_plan_handles_database_duplicate_race(service):

    service.plan_repository.create.side_effect = IntegrityError("dup")

    success, messages, _ = service.create_plan(STUDENT_ID, "3", "Main", "")

    assert success is False
    assert "already have a plan named" in messages[0]


def test_set_preferred_plan_uses_owned_plan_term(service):

    success, _ = service.set_preferred_plan(STUDENT_ID, PLAN_ID)

    assert success is True
    service.plan_repository.set_preferred.assert_called_once_with(
        PLAN_ID, STUDENT_ID, 3
    )


def test_set_preferred_rejects_plan_not_owned(service):

    service.plan_repository.find_by_id.return_value = None

    success, _ = service.set_preferred_plan(STUDENT_ID, 1)

    assert success is False
    service.plan_repository.set_preferred.assert_not_called()


# ----------------------------------------------------------------------
# FR-10: Add section
# ----------------------------------------------------------------------

def test_add_valid_section(service):

    success, messages, warnings = service.add_section(
        STUDENT_ID, PLAN_ID, "12"
    )

    assert success is True
    assert "Total planned credit hours: 6" in messages[0]
    assert warnings == []
    service.plan_repository.add_section.assert_called_once_with(
        PLAN_ID, STUDENT_ID, 12
    )


def test_add_section_requires_owned_plan(service):

    service.plan_repository.find_by_id.return_value = None

    success, _, _ = service.add_section(STUDENT_ID, 1, "12")

    assert success is False
    service.plan_repository.add_section.assert_not_called()


@pytest.mark.parametrize(
    "section_id, expected",
    [
        ("", "Please select a course section."),
        ("999", "The selected section does not exist."),
        ("1", "CSAI203 - Section 01 is already in this plan."),
        ("2", "Another section of CSAI203 is already in this plan."),
        ("30", "is not offered in Fall 2026"),
        ("40", "is not active"),
        ("44", "DSAI302 is not currently offered."),
        ("41", "has no available seats")
    ]
)
def test_add_section_rejections(service, section_id, expected):

    success, messages, _ = service.add_section(
        STUDENT_ID, PLAN_ID, section_id
    )

    assert success is False
    assert any(expected in message for message in messages)
    service.plan_repository.add_section.assert_not_called()


def test_add_section_with_unknown_seats_is_rejected(service):

    success, messages, _ = service.add_section(STUDENT_ID, PLAN_ID, "42")

    assert success is False
    assert any("Seat availability" in message for message in messages)
    service.plan_repository.add_section.assert_not_called()


def test_add_section_rejects_unmet_prerequisites(service):

    service.prerequisite_checker.check.return_value = {
        "status": INELIGIBLE,
        "unmet": [{
            "course_code": "CSAI201",
            "course_title": "Data Structures",
            "minimum_grade": "D"
        }],
        "reasons": []
    }

    success, messages, _ = service.add_section(STUDENT_ID, PLAN_ID, "12")

    assert success is False
    assert "do not meet the prerequisites" in messages[0]
    assert "CSAI201 Data Structures (minimum grade D)" in messages[0]
    service.prerequisite_checker.check.assert_called_once_with(
        STUDENT_ID, 3
    )
    service.plan_repository.add_section.assert_not_called()


def test_add_section_blocks_when_eligibility_requires_confirmation(service):

    service.prerequisite_checker.check.return_value = {
        "status": REQUIRES_CONFIRMATION,
        "unmet": [],
        "reasons": ["Academic records are incomplete."]
    }

    success, messages, _ = service.add_section(STUDENT_ID, PLAN_ID, "12")

    assert success is False
    assert "could not be confirmed" in messages[0]
    assert "Academic records are incomplete." in messages
    service.plan_repository.add_section.assert_not_called()


def test_add_section_rejects_schedule_conflict(service):

    success, messages, _ = service.add_section(STUDENT_ID, PLAN_ID, "3")

    assert success is False
    assert any(
        "Schedule conflict" in message
        and "Sunday from 10:00 to 10:30" in message
        for message in messages
    )
    service.plan_repository.add_section.assert_not_called()


def test_add_section_without_meetings_is_flagged_unverified(service):

    success, _, warnings = service.add_section(STUDENT_ID, PLAN_ID, "43")

    assert success is True
    assert any("unverified" in warning for warning in warnings)


def test_add_section_handles_duplicate_insert_race(service):

    service.plan_repository.add_section.side_effect = IntegrityError("dup")

    success, messages, _ = service.add_section(STUDENT_ID, PLAN_ID, "12")

    assert success is False
    assert "already in this plan" in messages[0]


# ----------------------------------------------------------------------
# FR-11: Remove and replace
# ----------------------------------------------------------------------

def test_remove_section_updates_credit_total(service):

    service.plan_repository.get_planned_sections.return_value = [
        SECTIONS[1], SECTIONS[12]
    ]

    success, messages = service.remove_section(STUDENT_ID, PLAN_ID, 12)

    assert success is True
    assert "Total planned credit hours: 3" in messages[0]
    service.plan_repository.remove_section.assert_called_once_with(
        PLAN_ID, STUDENT_ID, 12
    )


def test_remove_section_not_in_plan(service):

    success, messages = service.remove_section(STUDENT_ID, PLAN_ID, 12)

    assert success is False
    service.plan_repository.remove_section.assert_not_called()


def test_remove_section_database_failure(service):

    service.plan_repository.remove_section.side_effect = DatabaseError("x")

    success, _ = service.remove_section(STUDENT_ID, PLAN_ID, 1)

    assert success is False


def test_replace_section_success(service):

    success, messages, _ = service.replace_section(
        STUDENT_ID, PLAN_ID, 1, "2"
    )

    assert success is True
    assert "replaced with Section 02" in messages[0]
    service.plan_repository.replace_section.assert_called_once_with(
        PLAN_ID, STUDENT_ID, 1, 2
    )


def test_replacement_is_not_treated_as_duplicate_course(service):

    # Section 1 is being replaced, so section 2 (same course) is allowed.
    success, _, _ = service.replace_section(STUDENT_ID, PLAN_ID, 1, "2")

    assert success is True


@pytest.mark.parametrize(
    "old_id, new_id, expected",
    [
        (12, "2", "not in this plan"),
        (1, "", "Please select a replacement section."),
        (1, "1", "Please select a different section"),
        (1, "999", "does not exist"),
        (1, "3", "must be another section of CSAI203")
    ]
)
def test_replace_section_rejections(service, old_id, new_id, expected):

    success, messages, _ = service.replace_section(
        STUDENT_ID, PLAN_ID, old_id, new_id
    )

    assert success is False
    assert any(expected in message for message in messages)
    service.plan_repository.replace_section.assert_not_called()


def test_replace_validates_conflicts_against_other_sections(service):

    # Plan: section 1 (CSAI203) and section 3-like clash for replacement.
    clash = section_row(50, 4, "CSAI203", term_id=3)
    SECTIONS[50] = clash
    MEETINGS.append(meeting(50, "Thursday", "13:00", "14:00"))

    try:
        service.plan_repository.get_planned_sections.return_value = [
            SECTIONS[1], SECTIONS[12]
        ]

        success, messages, _ = service.replace_section(
            STUDENT_ID, PLAN_ID, 1, "50"
        )

    finally:
        SECTIONS.pop(50)
        MEETINGS.pop()

    assert success is False
    assert any("Schedule conflict" in message for message in messages)
    assert any("original section" in message for message in messages)
    service.plan_repository.replace_section.assert_not_called()


def test_replace_validates_prerequisites(service):

    service.prerequisite_checker.check.return_value = {
        "status": INELIGIBLE,
        "unmet": ["CSAI102"],
        "reasons": []
    }

    success, messages, _ = service.replace_section(
        STUDENT_ID, PLAN_ID, 1, "2"
    )

    assert success is False
    assert "original section CSAI203 - Section 01 was kept" in messages[-1]


def test_failed_replacement_keeps_original(service):

    service.plan_repository.replace_section.return_value = False

    success, messages, _ = service.replace_section(
        STUDENT_ID, PLAN_ID, 1, "2"
    )

    assert success is False
    assert "could not be saved" in messages[0]
    assert "was kept" in messages[1]


def test_replacement_database_error_keeps_original(service):

    service.plan_repository.replace_section.side_effect = DatabaseError("x")

    success, messages, _ = service.replace_section(
        STUDENT_ID, PLAN_ID, 1, "2"
    )

    assert success is False
    assert "was kept" in messages[1]


# ----------------------------------------------------------------------
# Plan details
# ----------------------------------------------------------------------

def test_plan_details_totals_and_options(service):

    service.plan_repository.get_planned_sections.return_value = [
        SECTIONS[1], SECTIONS[12]
    ]

    details = service.get_plan_details(STUDENT_ID, PLAN_ID)

    assert details["total_credit_hours"] == 6
    assert details["analysis"]["status"] == "conflict_free"

    available = {
        item["section"].section_id: item["course_already_planned"]
        for item in details["available_sections"]
    }

    assert available == {2: True, 3: False}

    assert [
        option.section_id
        for option in details["replacement_options"][1]
    ] == [2]


def test_plan_details_for_other_student_returns_none(service):

    service.plan_repository.find_by_id.return_value = None

    assert service.get_plan_details(STUDENT_ID, 1) is None


# ----------------------------------------------------------------------
# Prerequisite adapter (FR-07 integration)
# ----------------------------------------------------------------------

def test_checker_without_prerequisite_service_requires_confirmation():

    with patch(
        "src.app.services.semester_plan_service.load_prerequisite_service",
        return_value=None
    ):
        result = PrerequisiteChecker().check(STUDENT_ID, 3)

    assert result["status"] == REQUIRES_CONFIRMATION


def test_checker_exception_requires_confirmation():

    prerequisite_service = Mock()
    prerequisite_service.check_eligibility.side_effect = RuntimeError()

    result = PrerequisiteChecker(prerequisite_service).check(STUDENT_ID, 3)

    assert result["status"] == REQUIRES_CONFIRMATION


def test_checker_uses_agreed_interface():

    prerequisite_service = Mock()
    prerequisite_service.check_eligibility.return_value = {
        "status": "eligible",
        "satisfied": ["CSAI102"],
        "unmet": [],
        "reasons": []
    }

    result = PrerequisiteChecker(prerequisite_service).check(STUDENT_ID, 3)

    prerequisite_service.check_eligibility.assert_called_once_with(
        STUDENT_ID, 3
    )
    assert result["status"] == ELIGIBLE


@pytest.mark.parametrize(
    "raw, expected",
    [
        ({"eligible": True}, ELIGIBLE),
        ({"is_eligible": False}, INELIGIBLE),
        ({"eligible": True, "requires_confirmation": True},
         REQUIRES_CONFIRMATION),
        ({}, REQUIRES_CONFIRMATION),
        (None, REQUIRES_CONFIRMATION),
        ({"status": "unknown"}, REQUIRES_CONFIRMATION)
    ]
)
def test_normalize_eligibility_never_assumes_eligible(raw, expected):

    assert normalize_eligibility(raw)["status"] == expected


def test_normalize_mohab_unverified_result():
    result = normalize_eligibility({"status": "unverified", "eligible": False, "unverified": [{"course_code": "CSAI201", "reason": "Missing history"}]})
    assert result["status"] == REQUIRES_CONFIRMATION
    assert any("Missing history" in reason for reason in result["reasons"])

def test_normalize_mohab_unsatisfied_result():
    item = {"course_code": "CSAI201", "reason": "Grade too low"}
    result = normalize_eligibility({"status": "ineligible", "eligible": False, "unsatisfied": [item]})
    assert result["status"] == INELIGIBLE
    assert result["unmet"] == [item]
    assert any("Grade too low" in reason for reason in result["reasons"])
