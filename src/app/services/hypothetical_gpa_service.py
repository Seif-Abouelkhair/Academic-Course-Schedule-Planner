"""FR-26: Hypothetical ("what-if") GPA calculator.

A student picks one of their own semester plans and enters a hypothetical
grade for some or all of its planned courses. The projection reuses the
existing GPAService: the active grading scale, its grade points, its
include-in-GPA rules and its repeat-course policy (FR-16, FR-17, FR-20).

Hypothetical grades exist only in memory for the current request. They
are never passed to a repository write method and never stored in
CompletedCourses.
"""

from decimal import Decimal

from ..repositories.repository_factory import RepositoryFactory
from .gpa_service import GPAService


GRADE_FIELD_PREFIX = "grade_"


def parse_id(value):

    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return None

    return parsed if parsed > 0 else None


class HypotheticalGPAService:

    def __init__(self, gpa_service=None, plan_repository=None):

        self.gpa_service = gpa_service or GPAService()

        self.plan_repository = (
            plan_repository
            or RepositoryFactory.create_semester_plan_repository()
        )

    # ------------------------------------------------------------------
    # Form options
    # ------------------------------------------------------------------

    def get_plan_options(self, student_id):

        return self.plan_repository.find_by_student_id(student_id)

    def get_grade_options(self):
        """Grades of the active grading scale, best first."""

        scale, error = self.gpa_service.get_grading_scale()

        if error:
            return [], error

        rules = sorted(
            scale["grade_rules"],
            key=lambda rule: (-rule["points"], rule["grade"])
        )

        return rules, None

    def _existing_records(self, student_id):

        return list(
            self.gpa_service.completed_course_repository.find_by_student_id(
                student_id
            ) or []
        )

    def get_planned_courses(self, student_id, plan_id):
        """Returns (plan, term, courses) or None when the plan is not owned.

        Courses already recorded for the plan's own term are left out:
        a real grade already exists for that attempt.
        """

        parsed_plan_id = parse_id(plan_id)

        if parsed_plan_id is None:
            return None

        plan = self.plan_repository.find_by_id(parsed_plan_id, student_id)

        if plan is None:
            return None

        term = self.plan_repository.find_term_by_id(plan["term_id"])

        recorded_this_term = {
            record["course_id"]
            for record in self._existing_records(student_id)
            if record["term_id"] == plan["term_id"]
        }

        courses = {}

        for row in self.plan_repository.get_planned_sections(
            parsed_plan_id, student_id
        ):

            if row["course_id"] in recorded_this_term:
                continue

            courses.setdefault(row["course_id"], {
                "course_id": row["course_id"],
                "course_code": row["course_code"],
                "course_title": row["course_title"],
                "credit_hours": int(row["credit_hours"]),
                "section_number": row["section_number"],
            })

        return (
            plan,
            term,
            sorted(courses.values(), key=lambda course: course["course_code"])
        )

    # ------------------------------------------------------------------
    # Calculation
    # ------------------------------------------------------------------

    def calculate(self, student_id, plan_id, form):
        """Project the GPA. Returns a result dictionary (never None).

        form is any mapping holding grade_<course_id> fields. Fields for
        courses that are not in the student's selected plan are ignored.
        """

        result = {
            "errors": [],
            "entered": [],
            "current": None,
            "projected": None,
            "term": None,
            "change": None,
        }

        selection = self.get_planned_courses(student_id, plan_id)

        if selection is None:
            result["errors"].append("Semester plan not found.")
            return result

        plan, term, courses = selection

        scale, error = self.gpa_service.get_grading_scale()

        if error:
            result["errors"].append(error)
            return result

        grade_points = scale["grade_points"]

        hypothetical = []

        for index, course in enumerate(courses, start=1):

            raw = str(
                form.get(f"{GRADE_FIELD_PREFIX}{course['course_id']}") or ""
            ).strip().upper()

            if not raw:
                continue

            if raw not in grade_points:
                result["errors"].append(
                    f"\"{raw}\" is not a grade in the active grading scale "
                    f"({course['course_code']})."
                )
                continue

            # In-memory record shaped like a CompletedCourses row. Negative
            # identifiers cannot collide with stored records.
            hypothetical.append({
                "completed_course_id": -index,
                "student_id": student_id,
                "course_id": course["course_id"],
                "term_id": plan["term_id"],
                "grade": raw,
                "earned_credits": 0,
                "course_code": course["course_code"],
                "course_title": course["course_title"],
                "credit_hours": course["credit_hours"],
                "term_name": plan["term_name"],
                "start_date": term["start_date"] if term else None,
                "end_date": term["end_date"] if term else None,
            })

            result["entered"].append({
                **course,
                "grade": raw,
                "points": grade_points[raw],
                "include_in_gpa": scale["include_in_gpa"].get(raw, True),
            })

        if result["errors"]:
            return result

        if not hypothetical:
            result["errors"].append(
                "Enter at least one hypothetical grade to estimate your GPA."
            )
            return result

        existing = self._existing_records(student_id)

        policy = scale["repeat_policy"]
        include = scale["include_in_gpa"]

        calculate = self.gpa_service.calculate_gpa

        current = calculate(existing, grade_points, include, policy)
        projected = calculate(existing + hypothetical, grade_points, include, policy)

        # Same rule as GPAService.calculate_semester_gpa: every attempt in the term.
        term_records = [
            record for record in existing
            if record["term_id"] == plan["term_id"]
        ] + hypothetical

        term_result = calculate(term_records, grade_points, include, "all_attempts")

        change = None
        if current["gpa"] is not None and projected["gpa"] is not None:
            change = (projected["gpa"] - current["gpa"]).quantize(Decimal("0.01"))

        result.update({
            "plan": plan,
            "current": current,
            "projected": projected,
            "term": term_result,
            "change": change,
            "scale_name": scale["scale_name"],
            "repeat_course_policy": GPAService.REPEAT_POLICIES[policy],
        })

        return result
