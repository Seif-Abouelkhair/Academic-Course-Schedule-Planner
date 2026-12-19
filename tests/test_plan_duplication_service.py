"""FR-27: Unit tests for PlanDuplicationService (no database).

The real SemesterPlanService is used with in-memory repositories so that
duplication is checked with exactly the same section rules as FR-10.
"""

from datetime import date

import pytest
from mysql.connector import Error as DatabaseError
from mysql.connector.errors import IntegrityError

from src.app.services.plan_duplication_service import PlanDuplicationService
from src.app.services.semester_plan_service import SemesterPlanService


STUDENT_ID = 2
PLAN_ID = 3


def section(section_id, course_id, code, seats=20, active=1, term_id=3):

    return {
        "section_id": section_id,
        "course_id": course_id,
        "term_id": term_id,
        "section_number": "01",
        "instructor": None,
        "capacity": 40,
        "available_seats": seats,
        "is_active": active,
        "course_code": code,
        "course_title": f"{code} title",
        "credit_hours": 3,
        "course_is_active": 1,
        "term_name": "Fall 2026",
    }


def meeting(section_id, day, start, end):

    return {"meeting_id": section_id, "section_id": section_id,
            "day_of_week": day, "start_time": start, "end_time": end,
            "location": None}


class FakePlanRepository:

    def __init__(self, planned_ids, existing_names=(), term_end=date(2027, 1, 15)):
        self.planned_ids = planned_ids
        self.existing_names = {name.lower() for name in existing_names}
        self.term_end = term_end
        self.duplicate_calls = []
        self.duplicate_result = 99
        self.duplicate_error = None
        self.sections = None

    def find_by_id(self, plan_id, student_id):
        if (plan_id, student_id) == (PLAN_ID, STUDENT_ID):
            return {"plan_id": PLAN_ID, "student_id": STUDENT_ID, "term_id": 3,
                    "plan_name": "Fall 2026 - Main Plan", "term_name": "Fall 2026",
                    "is_preferred": 1}
        return None

    def find_term_by_id(self, term_id):
        return {"term_id": 3, "term_name": "Fall 2026",
                "start_date": date(2026, 9, 20), "end_date": self.term_end}

    def plan_name_exists(self, student_id, term_id, plan_name):
        return plan_name.lower() in self.existing_names

    def get_planned_sections(self, plan_id, student_id):
        return [self.sections[section_id] for section_id in self.planned_ids]

    def duplicate_plan(self, source_plan_id, student_id, name, section_ids):
        self.duplicate_calls.append((source_plan_id, student_id, name, list(section_ids)))
        if self.duplicate_error:
            raise self.duplicate_error
        return self.duplicate_result


class FakeSectionRepository:

    def __init__(self, sections, meetings):
        self.sections = sections
        self.meetings = meetings

    def find_by_id(self, section_id):
        return self.sections.get(section_id)

    def get_meeting_times(self, section_ids):
        return [m for m in self.meetings if m["section_id"] in section_ids]


class FakePrerequisiteChecker:

    def __init__(self, ineligible_course_ids=()):
        self.ineligible = set(ineligible_course_ids)

    def check(self, student_id, course_id):
        if course_id in self.ineligible:
            return {"status": "ineligible",
                    "unmet": [{"course_code": "CSAI102"}], "reasons": []}
        return {"status": "eligible", "unmet": [], "reasons": []}


SECTIONS = {
    1: section(1, 4, "CSAI203"),
    5: section(5, 9, "MATH303"),
    11: section(11, 12, "DSAI302"),
    13: section(13, 10, "DSAI301"),
}

MEETINGS = [
    meeting(1, "Sunday", "09:00:00", "10:30:00"),
    meeting(5, "Sunday", "12:00:00", "13:30:00"),
    meeting(11, "Thursday", "09:00:00", "12:00:00"),
    # Overlaps section 1 on Sunday.
    meeting(13, "Sunday", "10:00:00", "11:00:00"),
]


def build(planned_ids=(1, 5, 11), sections=None, ineligible=(), **plan_options):

    sections = dict(sections or SECTIONS)

    plan_repository = FakePlanRepository(list(planned_ids), **plan_options)
    plan_repository.sections = sections

    plan_service = SemesterPlanService(
        plan_repository=plan_repository,
        section_repository=FakeSectionRepository(sections, MEETINGS),
        prerequisite_checker=FakePrerequisiteChecker(ineligible)
    )
    plan_service._today = lambda: date(2026, 12, 5)

    return PlanDuplicationService(plan_service), plan_repository


def test_valid_plan_is_duplicated_with_all_sections():

    service, repository = build()

    success, messages, warnings, new_id = service.duplicate(
        STUDENT_ID, PLAN_ID, "  Fall 2026 - Copy  "
    )

    assert success is True
    assert new_id == 99
    assert repository.duplicate_calls == [
        (PLAN_ID, STUDENT_ID, "Fall 2026 - Copy", [1, 5, 11])
    ]
    assert "with 3 section(s) and 9 credit hours" in messages[0]
    assert "The original plan was not changed." in messages[0]
    assert warnings == []


def test_suggested_name_fits_the_name_limit():

    service, _ = build()

    plan = {"plan_name": "x" * 100}

    assert len(service.suggest_name(plan)) == 100
    assert service.suggest_name({"plan_name": "Main"}) == "Copy of Main"


@pytest.mark.parametrize("name, message", [
    ("", "Please enter a name for the new plan."),
    ("   ", "Please enter a name for the new plan."),
    ("x" * 101, "Plan name must not exceed 100 characters."),
])
def test_invalid_names_are_rejected(name, message):

    service, repository = build()

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, name)

    assert success is False
    assert messages == [message]
    assert repository.duplicate_calls == []


def test_name_already_used_in_the_term_is_rejected():

    service, repository = build(existing_names=["Fall 2026 - Main Plan"])

    success, messages, _, _ = service.duplicate(
        STUDENT_ID, PLAN_ID, "fall 2026 - main plan"
    )

    assert success is False
    assert "already have a plan named" in messages[0]
    assert repository.duplicate_calls == []


def test_another_students_plan_cannot_be_duplicated():

    service, repository = build()

    success, messages, _, new_id = service.duplicate(STUDENT_ID + 1, PLAN_ID, "Copy")

    assert (success, messages, new_id) == (False, ["Semester plan not found."], None)
    assert repository.duplicate_calls == []


def test_plan_for_an_ended_term_is_not_duplicated():

    service, repository = build(term_end=date(2026, 11, 1))

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert "no longer available for planning" in messages[0]
    assert repository.duplicate_calls == []


def test_full_section_blocks_the_whole_duplication():

    sections = dict(SECTIONS)
    sections[11] = section(11, 12, "DSAI302", seats=0)

    service, repository = build(sections=sections)

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert "DSAI302 - Section 01 has no available seats." in messages
    assert messages[-1] == "The original plan was not changed."
    assert repository.duplicate_calls == []


def test_unconfirmed_or_inactive_sections_block_duplication():

    sections = dict(SECTIONS)
    sections[5] = section(5, 9, "MATH303", seats=None)
    sections[11] = section(11, 12, "DSAI302", active=0)

    service, repository = build(sections=sections)

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert any("Seat availability for MATH303" in m for m in messages)
    assert "DSAI302 - Section 01 is not active." in messages
    assert repository.duplicate_calls == []


def test_ineligible_course_blocks_duplication():

    service, repository = build(ineligible=[4])

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert any("do not meet the prerequisites for CSAI203" in m for m in messages)
    assert repository.duplicate_calls == []


def test_scheduling_conflict_in_the_source_blocks_duplication():

    service, repository = build(planned_ids=(1, 13))

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert any(m.startswith("Schedule conflict:") for m in messages)
    assert repository.duplicate_calls == []


def test_empty_plan_can_be_duplicated():

    service, repository = build(planned_ids=())

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Empty copy")

    assert success is True
    assert repository.duplicate_calls[0][3] == []
    assert "with 0 section(s) and 0 credit hours" in messages[0]


def test_source_changed_during_copy_is_reported_safely():

    service, repository = build()
    repository.duplicate_result = None

    success, messages, _, new_id = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert (success, new_id) == (False, None)
    assert "changed while it was being copied" in messages[0]


def test_duplicate_key_race_is_reported_as_a_name_conflict():

    service, repository = build()
    repository.duplicate_error = IntegrityError(msg="Duplicate entry", errno=1062)

    success, messages, _, _ = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert success is False
    assert "already have a plan named \"Copy\"" in messages[0]


def test_database_failure_is_reported_without_details():

    service, repository = build()
    repository.duplicate_error = DatabaseError(msg="Lost connection", errno=2013)

    success, messages, _, new_id = service.duplicate(STUDENT_ID, PLAN_ID, "Copy")

    assert (success, new_id) == (False, None)
    assert messages == [
        "The plan could not be duplicated. Please try again.",
        "The original plan was not changed.",
    ]
