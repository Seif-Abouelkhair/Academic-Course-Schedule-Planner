"""FR-24: Semester timetable export as an iCalendar (.ics) file.

Each verified meeting of a planned section becomes one weekly recurring
event that starts on the first matching weekday on or after the academic
term's start date and repeats until the term's end date. Only actual
meeting times stored in the database are used; sections whose meeting
times are missing or incomplete are left out and reported, never guessed
(RFC 5545; FR-12 "unverified" meetings).
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import List

from ..repositories.repository_factory import RepositoryFactory
from .schedule_service import ScheduleService


logger = logging.getLogger(__name__)

DEFAULT_CALENDAR_TIMEZONE = "Africa/Cairo"

PRODUCT_ID = "-//Academic Course & Schedule Planner//CSAI 203//EN"

UID_DOMAIN = "academic-planner.local"

PYTHON_WEEKDAYS = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}

UNSAFE_FILENAME_CHARACTERS = re.compile(r"[^A-Za-z0-9_-]+")

MAX_LINE_OCTETS = 75


@dataclass
class CalendarExport:

    content: str
    filename: str
    event_count: int
    skipped_sections: List[str] = field(default_factory=list)
    timezone_name: str = ""


# ----------------------------------------------------------------------
# RFC 5545 text helpers
# ----------------------------------------------------------------------

def escape_text(value):
    """Escape a TEXT property value (RFC 5545, section 3.3.11)."""

    text = str(value or "")

    return (
        text.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def fold_line(line):
    """Fold a content line to at most 75 octets (RFC 5545, 3.1)."""

    encoded = line.encode("utf-8")

    if len(encoded) <= MAX_LINE_OCTETS:
        return line

    parts = []
    current = ""
    limit = MAX_LINE_OCTETS

    for character in line:

        size = len(character.encode("utf-8"))

        if len(current.encode("utf-8")) + size > limit:
            parts.append(current)
            current = ""
            # Continuation lines start with one space.
            limit = MAX_LINE_OCTETS - 1

        current += character

    parts.append(current)

    return "\r\n ".join(parts)


def format_offset(offset):

    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)

    return f"{sign}{total_minutes // 60:02d}{total_minutes % 60:02d}"


def format_local(value):

    return value.strftime("%Y%m%dT%H%M%S")


def first_weekday_on_or_after(start, day_name):

    target = PYTHON_WEEKDAYS[day_name]

    return start + timedelta(days=(target - start.weekday()) % 7)


def load_timezone(timezone_name):
    """Return a ZoneInfo, or None when the IANA zone is unavailable."""

    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    except ImportError:  # pragma: no cover - Python < 3.9
        return None

    try:
        return ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning(
            "Time zone %s is unavailable; exporting floating local times.",
            timezone_name
        )
        return None


def build_vtimezone(zone, timezone_name, first_day, last_day):
    """VTIMEZONE covering the term, built from the IANA database.

    Every UTC-offset change between the two dates becomes an explicit
    STANDARD or DAYLIGHT observance, so daylight saving time is honoured
    without hard-coding any rule.
    """

    start = datetime.combine(
        first_day - timedelta(days=1), time(0, 0), tzinfo=timezone.utc
    )
    end = datetime.combine(
        last_day + timedelta(days=2), time(0, 0), tzinfo=timezone.utc
    )

    def offset_at(moment):
        return moment.astimezone(zone).utcoffset()

    def observance(kind, local_start, offset_from, offset_to, name):
        lines = [
            f"BEGIN:{kind}",
            f"DTSTART:{format_local(local_start)}",
            f"TZOFFSETFROM:{format_offset(offset_from)}",
            f"TZOFFSETTO:{format_offset(offset_to)}",
        ]
        if name:
            lines.append(f"TZNAME:{escape_text(name)}")
        lines.append(f"END:{kind}")
        return lines

    lines = ["BEGIN:VTIMEZONE", f"TZID:{timezone_name}"]

    initial = start.astimezone(zone)
    initial_offset = initial.utcoffset()

    lines += observance(
        "DAYLIGHT" if initial.dst() else "STANDARD",
        initial.replace(tzinfo=None),
        initial_offset,
        initial_offset,
        initial.tzname()
    )

    previous_offset = initial_offset
    moment = start

    while moment < end:

        following = moment + timedelta(hours=1)
        following_offset = offset_at(following)

        if following_offset != previous_offset:

            # Narrow the transition down to the exact minute.
            low, high = moment, following
            while high - low > timedelta(minutes=1):
                middle = low + (high - low) / 2
                if offset_at(middle) == previous_offset:
                    low = middle
                else:
                    high = middle

            transition = high.replace(second=0, microsecond=0)
            after = transition.astimezone(zone)
            local_wall_time = (transition + previous_offset).replace(tzinfo=None)

            lines += observance(
                "DAYLIGHT" if after.dst() else "STANDARD",
                local_wall_time,
                previous_offset,
                following_offset,
                after.tzname()
            )

            previous_offset = following_offset

        moment = following

    lines.append("END:VTIMEZONE")

    return lines


class CalendarExportService:

    def __init__(
        self,
        plan_repository=None,
        schedule_service=None,
        timezone_name=DEFAULT_CALENDAR_TIMEZONE,
        clock=None
    ):

        self.plan_repository = (
            plan_repository
            or RepositoryFactory.create_semester_plan_repository()
        )

        self.schedule_service = schedule_service or ScheduleService()

        self.timezone_name = timezone_name or DEFAULT_CALENDAR_TIMEZONE

        self.clock = clock or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def build_filename(plan_name):

        safe_name = UNSAFE_FILENAME_CHARACTERS.sub(
            "_", str(plan_name or "")
        ).strip("_")

        return f"{(safe_name or 'semester_plan')[:80]}.ics"

    @staticmethod
    def _as_date(value):

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        return date.fromisoformat(str(value))

    def build_calendar(self, student_id, plan_id):
        """Return a CalendarExport, or None when the plan is not owned."""

        # Ownership: the repository only returns the student's own plan.
        plan = self.plan_repository.find_by_id(plan_id, student_id)

        if plan is None:
            return None

        term = self.plan_repository.find_term_by_id(plan["term_id"])

        if term is None:
            return None

        term_start = self._as_date(term["start_date"])
        term_end = self._as_date(term["end_date"])

        sections = self.schedule_service.build_sections(
            self.plan_repository.get_planned_sections(plan_id, student_id)
        )

        zone = load_timezone(self.timezone_name)

        stamp = self.clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        events = []
        skipped = []

        for section in sections:

            if not section.has_verified_meetings:
                skipped.append(section.label)
                continue

            for index, meeting in enumerate(section.meetings):

                first_day = first_weekday_on_or_after(
                    term_start, meeting.day_of_week
                )

                if first_day > term_end:
                    continue

                start_local = datetime.combine(
                    first_day, time(0, 0)
                ) + timedelta(minutes=meeting.start_minutes)

                end_local = datetime.combine(
                    first_day, time(0, 0)
                ) + timedelta(minutes=meeting.end_minutes)

                last_moment = datetime.combine(term_end, time(23, 59, 59))

                if zone is not None:
                    dtstart = f"DTSTART;TZID={self.timezone_name}:{format_local(start_local)}"
                    dtend = f"DTEND;TZID={self.timezone_name}:{format_local(end_local)}"
                    until = (
                        last_moment.replace(tzinfo=zone)
                        .astimezone(timezone.utc)
                        .strftime("%Y%m%dT%H%M%SZ")
                    )
                else:
                    dtstart = f"DTSTART:{format_local(start_local)}"
                    dtend = f"DTEND:{format_local(end_local)}"
                    until = format_local(last_moment)

                meeting_key = meeting.meeting_id or f"{meeting.day_of_week}-{index}"

                description = [
                    f"Section {section.section_number} of {section.course_code}",
                    f"Credit hours: {section.credit_hours}",
                ]

                if section.instructor:
                    description.append(f"Instructor: {section.instructor}")

                description.append(
                    f"Academic term: {plan['term_name']} "
                    f"({term_start.isoformat()} to {term_end.isoformat()})"
                )
                description.append(
                    "Planning draft only - not official registration."
                )

                event = [
                    "BEGIN:VEVENT",
                    f"UID:plan-{plan['plan_id']}-section-{section.section_id}-"
                    f"meeting-{meeting_key}@{UID_DOMAIN}",
                    f"DTSTAMP:{stamp}",
                    dtstart,
                    dtend,
                    f"RRULE:FREQ=WEEKLY;UNTIL={until}",
                    "SUMMARY:" + escape_text(
                        f"{section.course_code} {section.course_title} "
                        f"(Section {section.section_number})"
                    ),
                    "DESCRIPTION:" + escape_text("\n".join(description)),
                ]

                if meeting.location:
                    event.append("LOCATION:" + escape_text(meeting.location))

                event.append("END:VEVENT")

                events.append(event)

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            f"PRODID:{PRODUCT_ID}",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "X-WR-CALNAME:" + escape_text(
                f"{plan['plan_name']} - {plan['term_name']}"
            ),
        ]

        if skipped:
            lines.append("X-WR-CALDESC:" + escape_text(
                "Not exported because meeting times are missing or "
                "incomplete: " + ", ".join(skipped)
            ))

        if zone is not None:
            lines.append(f"X-WR-TIMEZONE:{self.timezone_name}")
            lines += build_vtimezone(zone, self.timezone_name, term_start, term_end)

        for event in events:
            lines += event

        lines.append("END:VCALENDAR")

        content = "\r\n".join(fold_line(line) for line in lines) + "\r\n"

        return CalendarExport(
            content=content,
            filename=self.build_filename(plan["plan_name"]),
            event_count=len(events),
            skipped_sections=skipped,
            timezone_name=self.timezone_name if zone is not None else "",
        )
