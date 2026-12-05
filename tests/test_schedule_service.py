from datetime import timedelta
from unittest.mock import Mock

import pytest

from src.app.models.meeting_time import MeetingTime, to_minutes
from src.app.models.section import Section
from src.app.services.schedule_service import ScheduleService


def meeting(day, start, end, section_id=1, location="Room 101"):

    return {
        "section_id": section_id,
        "day_of_week": day,
        "start_time": start,
        "end_time": end,
        "location": location
    }


def section(section_id, course_id, code, meetings, number="01"):

    return Section.from_dict(
        {
            "section_id": section_id,
            "course_id": course_id,
            "term_id": 3,
            "section_number": number,
            "course_code": code,
            "course_title": f"{code} Title",
            "credit_hours": 3,
            "capacity": 40,
            "available_seats": 10,
            "is_active": 1,
            "course_is_active": 1
        },
        [
            dict(item, section_id=section_id)
            for item in meetings
        ]
    )


@pytest.fixture
def service():

    return ScheduleService(section_repository=Mock())


# Time conversion

def test_to_minutes_accepts_mysql_timedelta():

    assert to_minutes(timedelta(hours=9, minutes=30)) == 570


def test_to_minutes_accepts_strings_and_rejects_invalid():

    assert to_minutes("13:45:00") == 825
    assert to_minutes("bad") is None
    assert to_minutes(None) is None


def test_meeting_with_end_before_start_is_incomplete():

    item = MeetingTime.from_dict(meeting("Sunday", "10:00", "09:00"))

    assert item.is_complete is False


# Overlap rule: start_a < end_b AND start_b < end_a

def test_overlapping_meetings_on_same_day_conflict(service):

    first = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:30")])
    second = section(3, 5, "CSAI204", [meeting("Sunday", "10:00", "11:30")])

    conflicts = service.find_conflicts([first, second])

    assert len(conflicts) == 1
    assert conflicts[0]["day"] == "Sunday"
    assert conflicts[0]["overlap_start"] == "10:00"
    assert conflicts[0]["overlap_end"] == "10:30"
    assert conflicts[0]["first"]["course_code"] == "CSAI203"
    assert conflicts[0]["second"]["course_code"] == "CSAI204"
    assert "Sunday from 10:00 to 10:30" in conflicts[0]["message"]


def test_adjacent_meetings_do_not_conflict(service):

    first = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:30")])
    second = section(3, 5, "CSAI204", [meeting("Sunday", "10:30", "12:00")])

    assert service.find_conflicts([first, second]) == []


def test_non_overlapping_meetings_do_not_conflict(service):

    first = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:00")])
    second = section(3, 5, "CSAI204", [meeting("Sunday", "13:00", "14:00")])

    assert service.find_conflicts([first, second]) == []


def test_same_time_on_different_days_does_not_conflict(service):

    first = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:30")])
    second = section(4, 5, "CSAI204", [meeting("Monday", "09:00", "10:30")])

    assert service.find_conflicts([first, second]) == []


def test_contained_interval_conflicts(service):

    first = section(11, 12, "DSAI", [meeting("Thursday", "09:00", "12:00")])
    second = section(12, 3, "CSAI201", [meeting("Thursday", "10:00", "11:00")])

    conflicts = service.find_conflicts([first, second])

    assert len(conflicts) == 1
    assert conflicts[0]["overlap_start"] == "10:00"
    assert conflicts[0]["overlap_end"] == "11:00"


def test_multiple_meetings_per_section_are_all_compared(service):

    first = section(1, 4, "CSAI203", [
        meeting("Sunday", "09:00", "10:30"),
        meeting("Tuesday", "09:00", "10:30")
    ])

    second = section(3, 5, "CSAI204", [
        meeting("Sunday", "10:00", "11:30"),
        meeting("Tuesday", "10:00", "11:30")
    ])

    conflicts = service.find_conflicts([first, second])

    assert [conflict["day"] for conflict in conflicts] == [
        "Sunday",
        "Tuesday"
    ]


def test_find_conflicts_with_only_reports_candidate_conflicts(service):

    existing_a = section(1, 4, "A", [meeting("Sunday", "09:00", "10:30")])
    existing_b = section(2, 5, "B", [meeting("Sunday", "09:30", "10:00")])
    candidate = section(3, 6, "C", [meeting("Monday", "09:00", "10:00")])

    assert service.find_conflicts_with(
        candidate,
        [existing_a, existing_b]
    ) == []

    clash = section(4, 7, "D", [meeting("Sunday", "10:00", "11:00")])

    conflicts = service.find_conflicts_with(
        clash,
        [existing_a, existing_b]
    )

    assert len(conflicts) == 1
    assert conflicts[0]["second"]["section_id"] == 4


# Missing meeting information

def test_section_without_meetings_is_unverified_not_conflict_free(service):

    verified = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:30")])
    missing = section(99, 12, "DSAI", [])

    analysis = service.analyze([verified, missing])

    assert analysis["status"] == "unverified"
    assert analysis["is_conflict_free"] is False
    assert analysis["unverified_section_ids"] == {99}


def test_incomplete_meeting_marks_section_unverified(service):

    broken = section(5, 9, "MATH303", [
        meeting("Sunday", "12:00", "13:30"),
        meeting("Tuesday", None, "13:30")
    ])

    analysis = service.analyze([broken])

    assert analysis["status"] == "unverified"


def test_verified_schedule_without_overlaps_is_conflict_free(service):

    first = section(1, 4, "CSAI203", [meeting("Sunday", "09:00", "10:30")])
    second = section(5, 9, "MATH303", [meeting("Sunday", "12:00", "13:30")])

    analysis = service.analyze([first, second])

    assert analysis["status"] == "conflict_free"
    assert analysis["is_conflict_free"] is True


def test_conflicts_take_priority_in_status(service):

    first = section(1, 4, "A", [meeting("Sunday", "09:00", "10:30")])
    second = section(3, 5, "B", [meeting("Sunday", "10:00", "11:30")])
    missing = section(99, 12, "C", [])

    analysis = service.analyze([first, second, missing])

    assert analysis["status"] == "conflicts"
    assert analysis["conflicting_section_ids"] == {1, 3}


def test_empty_schedule(service):

    assert service.analyze([])["status"] == "empty"


# Loading and timetable

def test_build_sections_attaches_meetings_from_repository():

    repository = Mock()

    repository.get_meeting_times.return_value = [
        meeting("Sunday", timedelta(hours=9), timedelta(hours=10), 1),
        meeting("Monday", timedelta(hours=9), timedelta(hours=10), 2)
    ]

    service = ScheduleService(section_repository=repository)

    rows = [
        {
            "section_id": section_id,
            "course_id": section_id,
            "term_id": 3,
            "section_number": "01",
            "course_code": f"C{section_id}",
            "course_title": "Title",
            "credit_hours": 3
        }
        for section_id in (1, 2, 3)
    ]

    sections = service.build_sections(rows)

    repository.get_meeting_times.assert_called_once_with([1, 2, 3])

    assert [len(item.meetings) for item in sections] == [1, 1, 0]
    assert sections[0].meetings[0].start_label == "09:00"


def test_build_sections_with_no_rows_skips_query():

    repository = Mock()

    assert ScheduleService(repository).build_sections([]) == []

    repository.get_meeting_times.assert_not_called()


def test_weekly_timetable_groups_sorts_and_flags_conflicts(service):

    first = section(1, 4, "A", [meeting("Sunday", "10:00", "11:00")])
    second = section(3, 5, "B", [meeting("Sunday", "09:00", "10:30")])
    friday = section(7, 6, "C", [meeting("Friday", "09:00", "10:00")])

    timetable = service.build_weekly_timetable([first, second, friday])

    days = {day["day"]: day["sessions"] for day in timetable["days"]}

    assert list(days)[:5] == [
        "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"
    ]
    assert "Friday" in days
    assert "Saturday" not in days

    assert [item["course_code"] for item in days["Sunday"]] == ["B", "A"]
    assert all(item["in_conflict"] for item in days["Sunday"])
    assert days["Friday"][0]["in_conflict"] is False
