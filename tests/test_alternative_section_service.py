# FR-14: Alternative section suggestions

from unittest.mock import Mock

import pytest

from src.app.models.section import Section
from src.app.services.alternative_section_service import (
    AlternativeSectionService
)
from src.app.services.schedule_service import ScheduleService


STUDENT_ID = 2
PLAN = {"plan_id": 3, "term_id": 3, "term_name": "Fall 2026"}


def section(section_id, course_id, day="Sunday", start="09:00",
            end="10:30", **overrides):

    data = {
        "section_id": section_id,
        "course_id": course_id,
        "term_id": 3,
        "section_number": f"{section_id:02d}",
        "course_code": f"C{course_id}",
        "course_title": "Title",
        "credit_hours": 3,
        "capacity": 40,
        "available_seats": 10,
        "is_active": 1,
        "course_is_active": 1
    }

    data.update(overrides)

    meetings = [] if day is None else [{
        "section_id": section_id,
        "day_of_week": day,
        "start_time": start,
        "end_time": end
    }]

    return Section.from_dict(data, meetings)


@pytest.fixture
def checker():

    checker = Mock()
    checker.check.return_value = {"status": "eligible"}

    return checker


@pytest.fixture
def schedule():

    return ScheduleService(section_repository=Mock())


@pytest.fixture
def service(schedule, checker):

    return AlternativeSectionService(schedule, checker)


def ids(options):

    return [option["section"].section_id for option in options]


def suggest(service, sections, term_sections):

    return service.suggest_for_plan(
        STUDENT_ID,
        PLAN,
        sections,
        term_sections,
        service.schedule_service.find_conflicts(sections)
    )


def test_plan_without_problems_has_no_suggestions(service):

    sections = [section(1, 4), section(5, 9, "Monday")]

    assert suggest(service, sections, [section(2, 4, "Tuesday")]) == []


def test_conflicting_sections_receive_fitting_alternatives(service):

    sections = [section(1, 4), section(3, 5)]
    term = sections + [section(2, 4, "Monday"), section(4, 5, "Sunday")]

    first, second = suggest(service, sections, term)

    assert "Schedule conflict" in first["reasons"][0]
    assert ids(first["suitable"]) == [2]
    assert first["message"] is None
    assert first["replace_section_id"] == 1

    # Section 4 also overlaps section 1, so it is not suggested.
    assert second["suitable"] == []
    assert ids(second["excluded"]) == [4]
    assert "No conflict-free alternative" in second["message"]


@pytest.mark.parametrize("problem, reason", [
    ({"is_active": 0}, "no longer active"),
    ({"available_seats": 0}, "no available seats"),
    ({"available_seats": None}, "not confirmed"),
    ({"course_is_active": 0}, "not currently offered")
])
def test_unavailable_section_receives_alternatives(service, problem, reason):

    suggestion, = suggest(
        service,
        [section(1, 4, **problem)],
        [section(2, 4, "Monday")]
    )

    assert reason in suggestion["reasons"][0]
    assert ids(suggestion["suitable"]) == [2]


@pytest.mark.parametrize("problem", [
    {"is_active": 0},
    {"available_seats": 0},
    {"available_seats": None}
])
def test_unavailable_alternatives_are_not_suggested(service, problem):

    suggestion, = suggest(
        service,
        [section(1, 4, available_seats=0)],
        [section(2, 4, "Monday", **problem)]
    )

    assert suggestion["suitable"] == suggestion["unverified"] == []
    assert ids(suggestion["excluded"]) == [2]


def test_only_same_course_and_term_are_considered(service):

    suggestion, = suggest(
        service,
        [section(1, 4, available_seats=0)],
        [
            section(1, 4),
            section(7, 5, "Monday"),
            section(8, 4, "Monday", term_id=4)
        ]
    )

    assert suggestion["suitable"] == []
    assert suggestion["excluded"] == []
    assert "Fall 2026" in suggestion["message"]


def test_alternative_without_meetings_is_unverified(service):

    suggestion, = suggest(
        service,
        [section(1, 4, available_seats=0)],
        [section(2, 4, None)]
    )

    assert suggestion["suitable"] == []
    assert ids(suggestion["unverified"]) == [2]
    assert "could not be fully checked" in suggestion["message"]


def test_missing_times_elsewhere_prevent_a_conflict_free_claim(service):

    suggestion, = suggest(
        service,
        [section(1, 4, available_seats=0), section(6, 9, None)],
        [section(2, 4, "Monday")]
    )

    assert suggestion["suitable"] == []
    assert "C9 - Section 06" in suggestion["unverified"][0]["message"]


def test_unconfirmed_prerequisites_stop_suggestions(service, checker):

    checker.check.return_value = {"status": "requires_confirmation"}

    suggestion, = suggest(
        service,
        [section(1, 4, available_seats=0)],
        [section(2, 4, "Monday")]
    )

    assert suggestion["suitable"] == []
    assert "Prerequisite eligibility" in suggestion["message"]


def test_refused_section_receives_alternatives(service):

    requested = section(3, 5)

    suggestion = service.suggest_for_request(
        STUDENT_ID, PLAN, requested,
        [section(1, 4)],
        [requested, section(4, 5, "Monday")]
    )

    assert ids(suggestion["suitable"]) == [4]
    assert suggestion["replace_section_id"] is None


def test_refused_replacement_keeps_the_replace_action(service):

    requested = section(2, 4, "Monday")
    planned = [section(1, 4), section(5, 9, "Monday")]

    suggestion = service.suggest_for_request(
        STUDENT_ID, PLAN, requested, planned,
        planned + [requested, section(6, 4, "Tuesday")]
    )

    # The section already in the plan is not offered as a replacement.
    assert ids(suggestion["suitable"]) == [6]
    assert suggestion["replace_section_id"] == 1


@pytest.mark.parametrize("requested", [
    None,
    section(1, 4),
    section(9, 6, term_id=4),
    section(9, 6, "Monday")
])
def test_request_without_a_solvable_problem_is_ignored(service, requested):

    assert service.suggest_for_request(
        STUDENT_ID, PLAN, requested, [section(1, 4)], []
    ) is None
