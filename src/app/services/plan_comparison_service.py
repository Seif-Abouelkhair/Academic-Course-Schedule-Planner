"""FR-25: Side-by-side comparison of two of a student's own semester plans.

For each plan the comparison shows the selected courses and sections,
total credit hours, schedule conflicts (reusing the FR-12 conflict
detection) and section availability. It then lists the course-level
differences between the two plans. Nothing is written to the database.
"""

from ..repositories.repository_factory import RepositoryFactory
from .schedule_service import ScheduleService


AVAILABLE = "available"
FULL = "full"
UNCONFIRMED = "unconfirmed"
INACTIVE = "inactive"

SAME_SECTION = "same_section"
DIFFERENT_SECTION = "different_section"
ONLY_FIRST = "only_first"
ONLY_SECOND = "only_second"


def parse_plan_id(value):

    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return None

    return parsed if parsed > 0 else None


def availability_of(section):
    """Availability status of one section, from its current data."""

    if not section.course_is_active or not section.is_active:
        status = INACTIVE
    elif not section.seat_information_available:
        status = UNCONFIRMED
    elif section.is_full:
        status = FULL
    else:
        status = AVAILABLE

    return {
        "status": status,
        "available_seats": section.available_seats,
        "capacity": section.capacity,
        "reason": section.unavailable_reason,
    }


class PlanComparisonService:

    def __init__(self, plan_repository=None, schedule_service=None):

        self.plan_repository = (
            plan_repository
            or RepositoryFactory.create_semester_plan_repository()
        )

        self.schedule_service = schedule_service or ScheduleService()

    def get_plans(self, student_id):

        return self.plan_repository.find_by_student_id(student_id)

    # ------------------------------------------------------------------
    # Input validation
    # ------------------------------------------------------------------

    @staticmethod
    def validate_selection(first_plan_id, second_plan_id):
        """Returns (first_id, second_id, errors)."""

        first_id = parse_plan_id(first_plan_id)
        second_id = parse_plan_id(second_plan_id)

        errors = []

        if first_id is None or second_id is None:
            errors.append("Please select two semester plans to compare.")
        elif first_id == second_id:
            errors.append("Please select two different semester plans.")

        return first_id, second_id, errors

    # ------------------------------------------------------------------
    # Comparison
    # ------------------------------------------------------------------

    def _summarize_plan(self, student_id, plan):

        sections = self.schedule_service.build_sections(
            self.plan_repository.get_planned_sections(
                plan["plan_id"], student_id
            )
        )

        analysis = self.schedule_service.analyze(sections)

        availability = {
            section.section_id: availability_of(section)
            for section in sections
        }

        return {
            "plan": plan,
            "sections": sections,
            "total_credit_hours": sum(
                section.credit_hours for section in sections
            ),
            "analysis": analysis,
            "availability": availability,
            "unavailable_count": sum(
                1 for item in availability.values()
                if item["status"] != AVAILABLE
            ),
        }

    @staticmethod
    def compare_sections(first_sections, second_sections):
        """Course-level differences between two lists of Section models."""

        first_by_course = {section.course_id: section for section in first_sections}
        second_by_course = {section.course_id: section for section in second_sections}

        rows = []

        for course_id in set(first_by_course) | set(second_by_course):

            first = first_by_course.get(course_id)
            second = second_by_course.get(course_id)
            reference = first or second

            if first and second:
                status = (
                    SAME_SECTION
                    if first.section_id == second.section_id
                    else DIFFERENT_SECTION
                )
            elif first:
                status = ONLY_FIRST
            else:
                status = ONLY_SECOND

            rows.append({
                "course_id": course_id,
                "course_code": reference.course_code,
                "course_title": reference.course_title,
                "credit_hours": reference.credit_hours,
                "first": first,
                "second": second,
                "status": status,
            })

        rows.sort(key=lambda row: (row["course_code"], row["course_id"]))

        def pick(status):
            return [row for row in rows if row["status"] == status]

        return {
            "rows": rows,
            "same_section": pick(SAME_SECTION),
            "different_section": pick(DIFFERENT_SECTION),
            "only_first": pick(ONLY_FIRST),
            "only_second": pick(ONLY_SECOND),
            "has_differences": any(
                row["status"] != SAME_SECTION for row in rows
            ),
        }

    def compare(self, student_id, first_plan_id, second_plan_id):
        """Return the comparison, or None if either plan is not owned."""

        # Ownership: the repository only returns the student's own plans.
        first_plan = self.plan_repository.find_by_id(first_plan_id, student_id)
        second_plan = self.plan_repository.find_by_id(second_plan_id, student_id)

        if first_plan is None or second_plan is None:
            return None

        first = self._summarize_plan(student_id, first_plan)
        second = self._summarize_plan(student_id, second_plan)

        differences = self.compare_sections(first["sections"], second["sections"])

        return {
            "first": first,
            "second": second,
            "differences": differences,
            "credit_difference": (
                second["total_credit_hours"] - first["total_credit_hours"]
            ),
            "same_term": first_plan["term_id"] == second_plan["term_id"],
        }
