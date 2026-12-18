# FR-13: Weekly time grid

from unittest.mock import Mock

import pytest

from src.app.models.section import Section
from src.app.services.schedule_service import ScheduleService
from src.app.services.timetable_layout_service import (
    COLOR_COUNT,
    TimetableLayoutService
)


def session(start, end):

    return {"start_minutes": int(start * 60), "end_minutes": int(end * 60)}


def section(section_id, course_id, meetings):

    return Section.from_dict(
        {
            "section_id": section_id,
            "course_id": course_id,
            "term_id": 3,
            "section_number": "01",
            "course_code": f"C{course_id}",
            "course_title": "Title",
            "credit_hours": 3,
            "available_seats": 10
        },
        [
            {
                "section_id": section_id,
                "day_of_week": day,
                "start_time": start,
                "end_time": end
            }
            for day, start, end in meetings
        ]
    )


@pytest.fixture
def layout():

    return TimetableLayoutService()


@pytest.fixture
def schedule():

    return ScheduleService(section_repository=Mock())


def test_courses_with_the_same_remainder_get_different_colors(layout):

    # Courses 4 and 12 shared one colour before (4 % 8 == 12 % 8).
    colors = layout.assign_colors([4, 9, 12])

    assert len(set(colors.values())) == 3
    assert colors[4] == 4


def test_every_color_is_used_before_one_repeats(layout):

    colors = layout.assign_colors(range(8, 8 + COLOR_COUNT))

    assert sorted(colors.values()) == list(range(COLOR_COUNT))


def test_more_courses_than_colors_still_works(layout):

    colors = layout.assign_colors(range(1, COLOR_COUNT + 4))

    assert len(colors) == COLOR_COUNT + 3
    assert set(colors.values()) == set(range(COLOR_COUNT))


def test_sessions_are_placed_by_time(layout):

    days = [{"day": "Sunday", "sessions": [session(9, 10), session(12, 13)]}]

    grid = layout.apply(days)

    assert grid == {
        "hours": ["09:00", "10:00", "11:00", "12:00"],
        "hour_count": 4
    }

    first, second = days[0]["sessions"]

    assert (first["top"], first["height"]) == (0, 25)
    assert (second["top"], second["height"]) == (75, 25)


def test_partial_hours_are_rounded_outwards(layout):

    days = [{"day": "Sunday", "sessions": [session(9.5, 10.25)]}]

    assert layout.apply(days)["hours"] == ["09:00", "10:00"]


def test_overlapping_sessions_are_side_by_side(layout):

    days = [{
        "day": "Sunday",
        "sessions": [session(9, 11), session(10, 12), session(12, 13)]
    }]

    layout.apply(days)

    first, second, third = days[0]["sessions"]

    assert (first["left"], first["width"]) == (0, 50)
    assert (second["left"], second["width"]) == (50, 50)

    # An adjacent class is not an overlap and uses the full width.
    assert (third["left"], third["width"]) == (0, 100)


def test_free_lane_is_reused(layout):

    days = [{
        "day": "Sunday",
        "sessions": [session(9, 12), session(9, 10), session(10, 11)]
    }]

    layout.apply(days)

    assert [item["lane"] for item in days[0]["sessions"]] == [0, 1, 1]
    assert all(item["lane_count"] == 2 for item in days[0]["sessions"])


def test_empty_timetable_has_no_hours(layout):

    assert layout.apply([{"day": "Sunday", "sessions": []}]) == {
        "hours": [],
        "hour_count": 0
    }


def test_every_meeting_of_a_section_is_displayed(schedule):

    timetable = schedule.build_weekly_timetable([
        section(1, 4, [
            ("Sunday", "09:00", "10:30"),
            ("Tuesday", "09:00", "10:30")
        ])
    ])

    used = [day["day"] for day in timetable["days"] if day["sessions"]]

    assert used == ["Sunday", "Tuesday"]
    assert timetable["courses"][0]["course_code"] == "C4"


def test_partly_known_section_is_marked_unverified(schedule):

    planned = section(1, 4, [
        ("Sunday", "09:00", "10:30"),
        ("Tuesday", None, None)
    ])

    timetable = schedule.build_weekly_timetable([planned])

    sessions = [
        item for day in timetable["days"] for item in day["sessions"]
    ]

    assert len(sessions) == 1
    assert sessions[0]["is_unverified"] is True
    assert timetable["unverified_sections"] == [planned]
    assert schedule.analyze([planned])["is_conflict_free"] is False
