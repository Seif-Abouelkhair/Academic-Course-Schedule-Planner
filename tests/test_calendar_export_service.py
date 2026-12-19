"""FR-24: Unit tests for CalendarExportService (no database)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from src.app.services.calendar_export_service import (
    CalendarExportService,
    escape_text,
    first_weekday_on_or_after,
    fold_line
)
from src.app.services.schedule_service import ScheduleService


STUDENT_ID = 2
PLAN_ID = 3

FIXED_CLOCK = lambda: datetime(2026, 12, 18, 10, 0, tzinfo=timezone.utc)


def section_row(section_id, course_code, title, number="01"):

    return {
        "section_id": section_id,
        "course_id": section_id * 10,
        "term_id": 3,
        "section_number": number,
        "instructor": "Dr. Example",
        "capacity": 40,
        "available_seats": 20,
        "is_active": 1,
        "course_code": course_code,
        "course_title": title,
        "credit_hours": 3,
        "course_is_active": 1,
    }


class FakePlanRepository:

    def __init__(self, rows, term=None):
        self.rows = rows
        self.term = term or {
            "term_id": 3,
            "term_name": "Fall 2026",
            "start_date": date(2026, 9, 20),
            "end_date": date(2027, 1, 15),
        }

    def find_by_id(self, plan_id, student_id):
        if plan_id == PLAN_ID and student_id == STUDENT_ID:
            return {
                "plan_id": PLAN_ID,
                "student_id": STUDENT_ID,
                "term_id": 3,
                "plan_name": "Fall 2026 - Main Plan",
                "term_name": "Fall 2026",
            }
        return None

    def find_term_by_id(self, term_id):
        return self.term

    def get_planned_sections(self, plan_id, student_id):
        assert (plan_id, student_id) == (PLAN_ID, STUDENT_ID)
        return list(self.rows)


class FakeSectionRepository:

    def __init__(self, meetings):
        self.meetings = meetings

    def get_meeting_times(self, section_ids):
        return [m for m in self.meetings if m["section_id"] in section_ids]


def meeting(meeting_id, section_id, day, start, end, location="Room 101"):

    return {
        "meeting_id": meeting_id,
        "section_id": section_id,
        "day_of_week": day,
        "start_time": start,
        "end_time": end,
        "location": location,
    }


def build_service(rows, meetings, timezone_name="Africa/Cairo", term=None):

    return CalendarExportService(
        plan_repository=FakePlanRepository(rows, term),
        schedule_service=ScheduleService(FakeSectionRepository(meetings)),
        timezone_name=timezone_name,
        clock=FIXED_CLOCK
    )


def unfold(content):

    return content.replace("\r\n ", "")


def events(content):

    blocks = unfold(content).split("BEGIN:VEVENT\r\n")[1:]
    return [block.split("END:VEVENT")[0] for block in blocks]


# ----------------------------------------------------------------------
# Text helpers
# ----------------------------------------------------------------------

def test_escape_text_follows_rfc5545():

    assert escape_text("a,b;c\\d\ne") == "a\\,b\\;c\\\\d\\ne"


def test_fold_line_keeps_lines_within_75_octets_and_is_reversible():

    line = "DESCRIPTION:" + "معلومات المقرر " * 20

    folded = fold_line(line)

    assert all(len(part.encode("utf-8")) <= 75 for part in folded.split("\r\n"))
    assert folded.replace("\r\n ", "") == line


def test_short_line_is_not_folded():

    assert fold_line("VERSION:2.0") == "VERSION:2.0"


@pytest.mark.parametrize("day, expected", [
    ("Sunday", date(2026, 9, 20)),
    ("Monday", date(2026, 9, 21)),
    ("Thursday", date(2026, 9, 24)),
    ("Saturday", date(2026, 9, 26)),
])
def test_first_weekday_on_or_after_term_start(day, expected):

    assert first_weekday_on_or_after(date(2026, 9, 20), day) == expected


# ----------------------------------------------------------------------
# Calendar content
# ----------------------------------------------------------------------

def test_calendar_uses_actual_meetings_and_term_dates():

    service = build_service(
        [section_row(1, "CSAI203", "Introduction to Software Engineering")],
        [
            meeting(1, 1, "Sunday", "09:00:00", "10:30:00"),
            meeting(2, 1, "Tuesday", timedelta(hours=9), timedelta(hours=10, minutes=30)),
        ]
    )

    export = service.build_calendar(STUDENT_ID, PLAN_ID)

    assert export.event_count == 2
    assert export.skipped_sections == []
    assert export.filename == "Fall_2026_-_Main_Plan.ics"

    first, second = events(export.content)

    assert "DTSTART;TZID=Africa/Cairo:20260920T090000" in first
    assert "DTEND;TZID=Africa/Cairo:20260920T103000" in first
    assert "DTSTART;TZID=Africa/Cairo:20260922T090000" in second
    # Term ends 2027-01-15 23:59:59 in Cairo (UTC+2 in January).
    assert "RRULE:FREQ=WEEKLY;UNTIL=20270115T215959Z" in first
    assert "SUMMARY:CSAI203 Introduction to Software Engineering (Section 01)" in first
    assert "LOCATION:Room 101" in first
    assert "DTSTAMP:20261218T100000Z" in first


def test_calendar_is_a_valid_icalendar_document():

    export = build_service(
        [section_row(1, "CSAI203", "Software Engineering")],
        [meeting(1, 1, "Sunday", "09:00:00", "10:30:00")]
    ).build_calendar(STUDENT_ID, PLAN_ID)

    lines = export.content.split("\r\n")

    assert lines[0] == "BEGIN:VCALENDAR"
    assert "VERSION:2.0" in lines
    assert any(line.startswith("PRODID:") for line in lines)
    assert export.content.endswith("END:VCALENDAR\r\n")
    assert "\n" not in export.content.replace("\r\n", "")
    assert export.content.count("BEGIN:VEVENT") == export.content.count("END:VEVENT")


def test_vtimezone_includes_egypt_daylight_saving_change():

    content = build_service(
        [section_row(1, "CSAI203", "Software Engineering")],
        [meeting(1, 1, "Sunday", "09:00:00", "10:30:00")]
    ).build_calendar(STUDENT_ID, PLAN_ID).content

    assert "BEGIN:VTIMEZONE\r\nTZID:Africa/Cairo" in content
    # Fall 2026 starts in summer time (+0300) and moves to +0200 in October.
    assert "TZOFFSETFROM:+0300\r\nTZOFFSETTO:+0200" in content


def test_sections_without_verified_meetings_are_not_invented():

    service = build_service(
        [
            section_row(1, "CSAI203", "Software Engineering"),
            section_row(2, "DSAI302", "Data Visualization"),
            section_row(3, "MATH303", "Linear and Nonlinear Programming"),
        ],
        [
            meeting(1, 1, "Sunday", "09:00:00", "10:30:00"),
            # Section 2 has no meetings; section 3 has an incomplete one.
            meeting(3, 3, "Monday", None, "10:00:00"),
        ]
    )

    export = service.build_calendar(STUDENT_ID, PLAN_ID)

    assert export.event_count == 1
    assert export.skipped_sections == [
        "DSAI302 - Section 01",
        "MATH303 - Section 01",
    ]
    assert "DSAI302" not in "".join(events(export.content))
    assert "X-WR-CALDESC:" in export.content


def test_plan_without_meetings_produces_no_events():

    export = build_service(
        [section_row(2, "DSAI302", "Data Visualization")], []
    ).build_calendar(STUDENT_ID, PLAN_ID)

    assert export.event_count == 0
    assert "BEGIN:VEVENT" not in export.content


def test_other_students_plan_is_not_exported():

    service = build_service([], [])

    assert service.build_calendar(STUDENT_ID + 1, PLAN_ID) is None
    assert service.build_calendar(STUDENT_ID, 999) is None


def test_unknown_time_zone_falls_back_to_floating_local_times():

    export = build_service(
        [section_row(1, "CSAI203", "Software Engineering")],
        [meeting(1, 1, "Sunday", "09:00:00", "10:30:00")],
        timezone_name="Not/A_Zone"
    ).build_calendar(STUDENT_ID, PLAN_ID)

    assert "VTIMEZONE" not in export.content
    assert "DTSTART:20260920T090000" in export.content
    assert "UNTIL=20270115T235959" in export.content
    assert export.timezone_name == ""


def test_meeting_day_after_term_end_is_skipped():

    short_term = {
        "term_id": 3,
        "term_name": "Short",
        "start_date": date(2026, 9, 20),  # Sunday
        "end_date": date(2026, 9, 21),    # Monday
    }

    export = build_service(
        [section_row(1, "CSAI203", "Software Engineering")],
        [
            meeting(1, 1, "Sunday", "09:00:00", "10:30:00"),
            meeting(2, 1, "Thursday", "09:00:00", "10:30:00"),
        ],
        term=short_term
    ).build_calendar(STUDENT_ID, PLAN_ID)

    assert export.event_count == 1


def test_special_characters_are_escaped_in_event_text():

    row = section_row(1, "CSAI203", "Design, Testing; and Delivery")

    content = build_service(
        [row], [meeting(1, 1, "Sunday", "09:00:00", "10:30:00", "Hall A, Floor 2")]
    ).build_calendar(STUDENT_ID, PLAN_ID).content

    assert "SUMMARY:CSAI203 Design\\, Testing\\; and Delivery (Section 01)" in unfold(content)
    assert "LOCATION:Hall A\\, Floor 2" in content
