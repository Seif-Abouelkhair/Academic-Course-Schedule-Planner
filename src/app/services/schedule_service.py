from collections import defaultdict

from ..models.meeting_time import WEEK_DAYS, format_minutes
from ..models.section import Section
from ..repositories.repository_factory import RepositoryFactory

from .timetable_layout_service import TimetableLayoutService


# Days always displayed in the weekly timetable (Egyptian work week).
DEFAULT_TIMETABLE_DAYS = (
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday"
)

STATUS_EMPTY = "empty"
STATUS_CONFLICTS = "conflicts"
STATUS_UNVERIFIED = "unverified"
STATUS_CONFLICT_FREE = "conflict_free"

ALTERNATIVE_SUITABLE = "suitable"
ALTERNATIVE_UNVERIFIED = "unverified"
ALTERNATIVE_CONFLICT = "conflict"
ALTERNATIVE_UNAVAILABLE = "unavailable"


class ScheduleService:
    """FR-12: Reusable schedule conflict detection.

    Works on Section models so it can be reused by any feature
    (semester plans, timetable generation, alternative sections).
    """

    def __init__(self, section_repository=None, layout_service=None):

        self.section_repository = (
            section_repository
            or RepositoryFactory.create_section_repository()
        )

        self.layout_service = layout_service or TimetableLayoutService()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    # FR-12: Retrieve meeting times and build Section models
    def build_sections(self, section_rows):

        section_rows = list(section_rows or [])

        if not section_rows:
            return []

        meeting_rows = self.section_repository.get_meeting_times(
            [row["section_id"] for row in section_rows]
        )

        meetings_by_section = defaultdict(list)

        for meeting in meeting_rows:
            meetings_by_section[meeting["section_id"]].append(meeting)

        return [
            Section.from_dict(
                row,
                meetings_by_section.get(row["section_id"], [])
            )
            for row in section_rows
        ]

    # ------------------------------------------------------------------
    # Conflict detection
    # ------------------------------------------------------------------

    @staticmethod
    def meetings_overlap(first, second):
        """Standard interval overlap: start_a < end_b AND start_b < end_a.

        Adjacent classes (one ends exactly when the other starts)
        do not overlap. Incomplete meetings are never compared.
        """

        if not (first.is_complete and second.is_complete):
            return False

        if first.day_of_week != second.day_of_week:
            return False

        return (
            first.start_minutes < second.end_minutes
            and second.start_minutes < first.end_minutes
        )

    @staticmethod
    def _describe_section(section, meeting):

        return {
            "section_id": section.section_id,
            "course_id": section.course_id,
            "course_code": section.course_code,
            "course_title": section.course_title,
            "section_number": section.section_number,
            "label": section.label,
            "start_time": meeting.start_label,
            "end_time": meeting.end_label,
            "location": meeting.location
        }

    def _compare_sections(self, first, second):

        conflicts = []

        for first_meeting in first.meetings:

            for second_meeting in second.meetings:

                if not self.meetings_overlap(
                    first_meeting,
                    second_meeting
                ):
                    continue

                overlap_start = max(
                    first_meeting.start_minutes,
                    second_meeting.start_minutes
                )

                overlap_end = min(
                    first_meeting.end_minutes,
                    second_meeting.end_minutes
                )

                day = first_meeting.day_of_week

                conflicts.append({
                    "day": day,
                    "overlap_start": format_minutes(overlap_start),
                    "overlap_end": format_minutes(overlap_end),
                    "overlap_start_minutes": overlap_start,
                    "first": self._describe_section(
                        first,
                        first_meeting
                    ),
                    "second": self._describe_section(
                        second,
                        second_meeting
                    ),
                    "message": (
                        f"{first.label} ({first.course_title}) and "
                        f"{second.label} ({second.course_title}) "
                        f"overlap on {day} from "
                        f"{format_minutes(overlap_start)} to "
                        f"{format_minutes(overlap_end)}."
                    )
                })

        return conflicts

    @staticmethod
    def _sort_conflicts(conflicts):

        return sorted(
            conflicts,
            key=lambda conflict: (
                WEEK_DAYS.index(conflict["day"]),
                conflict["overlap_start_minutes"]
            )
        )

    # FR-12: Every overlapping pair of sections in a schedule
    def find_conflicts(self, sections):

        conflicts = []

        for index, first in enumerate(sections):

            for second in sections[index + 1:]:

                if first.section_id == second.section_id:
                    continue

                conflicts.extend(
                    self._compare_sections(first, second)
                )

        return self._sort_conflicts(conflicts)

    # FR-10/FR-11: Conflicts introduced by one candidate section
    def find_conflicts_with(self, candidate, sections):

        conflicts = []

        for section in sections:

            if section.section_id == candidate.section_id:
                continue

            conflicts.extend(
                self._compare_sections(section, candidate)
            )

        return self._sort_conflicts(conflicts)

    # FR-12: Sections with missing or incomplete meeting times
    @staticmethod
    def get_unverified_sections(sections):

        return [
            section
            for section in sections
            if not section.has_verified_meetings
        ]

    # FR-12: Full analysis of a schedule
    def analyze(self, sections):

        sections = list(sections)

        conflicts = self.find_conflicts(sections)

        unverified = self.get_unverified_sections(sections)

        conflicting_ids = set()

        for conflict in conflicts:
            conflicting_ids.add(conflict["first"]["section_id"])
            conflicting_ids.add(conflict["second"]["section_id"])

        if not sections:
            status = STATUS_EMPTY
        elif conflicts:
            status = STATUS_CONFLICTS
        elif unverified:
            status = STATUS_UNVERIFIED
        else:
            status = STATUS_CONFLICT_FREE

        return {
            "status": status,
            "conflicts": conflicts,
            "conflicting_section_ids": conflicting_ids,
            "unverified_sections": unverified,
            "unverified_section_ids": {
                section.section_id for section in unverified
            },
            # Only verified meeting data can prove a conflict-free plan.
            "is_conflict_free": status == STATUS_CONFLICT_FREE
        }

    # ------------------------------------------------------------------
    # Alternative sections
    # ------------------------------------------------------------------

    # FR-14: Can this section be used beside the other planned sections?
    def evaluate_alternative(self, candidate, other_sections):
        """Returns (status, message) for one possible alternative."""

        if candidate.unavailable_reason:
            return ALTERNATIVE_UNAVAILABLE, candidate.unavailable_reason

        conflicts = self.find_conflicts_with(candidate, other_sections)

        if conflicts:
            return ALTERNATIVE_CONFLICT, conflicts[0]["message"]

        if not candidate.has_verified_meetings:
            return ALTERNATIVE_UNVERIFIED, (
                "Meeting times are missing or incomplete."
            )

        unverified = self.get_unverified_sections(other_sections)

        # A missing time elsewhere could still hide a conflict.
        if unverified:
            return ALTERNATIVE_UNVERIFIED, (
                "Cannot be fully checked because meeting times are "
                "missing for "
                + ", ".join(section.label for section in unverified)
                + "."
            )

        return ALTERNATIVE_SUITABLE, "Fits your other planned sections."

    # FR-14: Other sections of the same course, grouped by suitability
    def suggest_alternatives(self, section, candidates, other_sections):

        result = {"suitable": [], "unverified": [], "excluded": []}

        for candidate in candidates:

            if (
                candidate.section_id == section.section_id
                or candidate.course_id != section.course_id
                or candidate.term_id != section.term_id
            ):
                continue

            status, message = self.evaluate_alternative(
                candidate,
                other_sections
            )

            group = (
                status
                if status in (ALTERNATIVE_SUITABLE, ALTERNATIVE_UNVERIFIED)
                else "excluded"
            )

            result[group].append({
                "section": candidate,
                "status": status,
                "message": message
            })

        return result

    # ------------------------------------------------------------------
    # Weekly timetable
    # ------------------------------------------------------------------

    # FR-13: Weekly time grid with conflicts and unverified sections
    def build_weekly_timetable(self, sections, analysis=None):

        analysis = analysis or self.analyze(sections)

        colors = self.layout_service.assign_colors(
            section.course_id for section in sections
        )

        sessions_by_day = defaultdict(list)

        for section in sections:

            for meeting in section.meetings:

                if not meeting.is_complete:
                    continue

                sessions_by_day[meeting.day_of_week].append({
                    "section_id": section.section_id,
                    "course_code": section.course_code,
                    "course_title": section.course_title,
                    "section_number": section.section_number,
                    "instructor": section.instructor,
                    "location": meeting.location,
                    "start_time": meeting.start_label,
                    "end_time": meeting.end_label,
                    "start_minutes": meeting.start_minutes,
                    "end_minutes": meeting.end_minutes,
                    "in_conflict": (
                        section.section_id
                        in analysis["conflicting_section_ids"]
                    ),
                    "is_unverified": (
                        section.section_id
                        in analysis["unverified_section_ids"]
                    ),
                    "color_index": colors[section.course_id]
                })

        days = [
            {
                "day": day,
                "sessions": sorted(
                    sessions_by_day.get(day, []),
                    key=lambda session: session["start_minutes"]
                )
            }
            for day in WEEK_DAYS
            if day in DEFAULT_TIMETABLE_DAYS or sessions_by_day.get(day)
        ]

        grid = self.layout_service.apply(days)

        return {
            "days": days,
            "hours": grid["hours"],
            "hour_count": grid["hour_count"],
            "courses": [
                {
                    "course_code": section.course_code,
                    "course_title": section.course_title,
                    "color_index": colors[section.course_id]
                }
                for section in sections
            ],
            "unverified_sections": analysis["unverified_sections"]
        }
