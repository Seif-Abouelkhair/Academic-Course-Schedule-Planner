from collections import defaultdict

from ..repositories.repository_factory import RepositoryFactory

from .progress_service import ProgressService


REQUIREMENT_COMPLETED = "completed"
REQUIREMENT_IN_PROGRESS = "in_progress"
REQUIREMENT_NOT_STARTED = "not_started"
REQUIREMENT_NOT_CONFIGURED = "not_configured"

COURSE_COMPLETED = "completed"
COURSE_FAILED = "failed"
COURSE_UNVERIFIED = "unverified"
COURSE_NOT_TAKEN = "not_taken"


class GraduationService:
    """FR-22: Compares academic records with the degree requirements.

    Only configured data is used. A requirement whose course list is
    missing or too short is reported as incomplete, never guessed.

    The database does not say whether a linked course is compulsory, so
    a requirement is completed when its credit hours have been earned.
    """

    DISCLAIMER = (
        "Graduation progress is an estimate based on recorded academic "
        "data. It is not an official graduation decision."
    )

    def __init__(
        self,
        requirement_repository=None,
        completed_course_repository=None,
        progress_service=None
    ):

        self.requirement_repository = (
            requirement_repository
            or RepositoryFactory.create_degree_requirement_repository()
        )

        self.completed_course_repository = (
            completed_course_repository
            or RepositoryFactory.create_completed_course_repository()
        )

        self.progress_service = progress_service or ProgressService()

    # Failed and repeated attempts follow the FR-08 credit policy
    def _evaluate_course(self, course, attempts):

        statistics = (
            self.progress_service.calculate_credit_statistics(attempts)
        )

        if statistics["completed_courses"]:
            status = COURSE_COMPLETED
        elif statistics["unverified_attempts"]:
            status = COURSE_UNVERIFIED
        elif attempts:
            status = COURSE_FAILED
        else:
            status = COURSE_NOT_TAKEN

        return {
            "course_id": course["course_id"],
            "course_code": course["course_code"],
            "course_title": course["course_title"],
            "credit_hours": course["credit_hours"],
            "is_active": bool(course.get("is_active", True)),
            "status": status,
            "earned_credit_hours": statistics["earned_credit_hours"]
        }

    def _evaluate_requirement(self, requirement, courses):

        required = requirement["required_credit_hours"]

        earned = sum(course["earned_credit_hours"] for course in courses)

        # Extra credits in one requirement never fill another one.
        counted = min(earned, required)

        listed_credits = sum(course["credit_hours"] for course in courses)

        if counted >= required:
            status = REQUIREMENT_COMPLETED
        elif not courses:
            status = REQUIREMENT_NOT_CONFIGURED
        elif counted > 0:
            status = REQUIREMENT_IN_PROGRESS
        else:
            status = REQUIREMENT_NOT_STARTED

        completed_courses = [
            course for course in courses
            if course["status"] == COURSE_COMPLETED
        ]

        remaining_courses = [
            course for course in courses
            if course["status"] != COURSE_COMPLETED
        ]

        return {
            "requirement_id": requirement["requirement_id"],
            "requirement_name": requirement["requirement_name"],
            "required_credit_hours": required,
            "earned_credit_hours": counted,
            "remaining_credit_hours": required - counted,
            "progress_percentage": (
                self.progress_service.calculate_progress_percentage(
                    counted,
                    required
                )
            ),
            "status": status,
            "completed_courses": completed_courses,
            # A completed requirement needs no further courses.
            "remaining_courses": (
                [] if status == REQUIREMENT_COMPLETED
                else remaining_courses
            ),
            "unlisted_credit_hours": max(required - listed_credits, 0)
        }

    def _build_warnings(self, requirements, courses, progress):

        warnings = []

        if not requirements:

            warnings.append(
                "No degree requirements are configured for your program, "
                "so only total credit hours can be shown."
            )

        else:

            incomplete = [
                requirement["requirement_name"]
                for requirement in requirements
                if requirement["unlisted_credit_hours"]
            ]

            if incomplete:
                warnings.append(
                    "The configured course lists do not cover all the "
                    "required credit hours for: "
                    + ", ".join(incomplete)
                    + ". These results are only partially available."
                )

            total = sum(
                requirement["required_credit_hours"]
                for requirement in requirements
            )

            if total != progress["required_credit_hours"]:
                warnings.append(
                    f"The requirements add up to {total} credit hours, "
                    "but the program requires "
                    f"{progress['required_credit_hours']}."
                )

        requirements_by_course = defaultdict(set)

        for course in courses:
            requirements_by_course[course["course_code"]].add(
                course["requirement_id"]
            )

        shared = sorted(
            code for code, linked in requirements_by_course.items()
            if len(linked) > 1
        )

        if shared:
            warnings.append(
                "These courses are linked to more than one requirement "
                "and are shown in each: " + ", ".join(shared) + "."
            )

        if progress["unverified_attempts"]:
            warnings.append(
                "Some academic records could not be verified and were "
                "not counted."
            )

        if progress["warning"]:
            warnings.append(progress["warning"])

        return warnings

    # FR-22: Estimated progress toward every degree requirement
    def get_graduation_progress(self, student_id):

        progress = self.progress_service.get_academic_progress(student_id)

        if progress.get("error"):

            return {
                "error": progress["error"],
                "disclaimer": self.DISCLAIMER
            }

        program_id = progress["program_id"]

        requirement_rows = (
            self.requirement_repository.find_by_program_id(program_id)
        )

        course_rows = (
            self.requirement_repository
            .find_courses_by_program_id(program_id)
        )

        records = self.completed_course_repository.find_by_student_id(
            student_id
        )

        attempts_by_course = defaultdict(list)

        for record in records:
            attempts_by_course[record["course_id"]].append(record)

        courses_by_requirement = defaultdict(list)

        for row in course_rows:
            courses_by_requirement[row["requirement_id"]].append(
                self._evaluate_course(
                    row,
                    attempts_by_course.get(row["course_id"], [])
                )
            )

        requirements = [
            self._evaluate_requirement(
                requirement,
                courses_by_requirement[requirement["requirement_id"]]
            )
            for requirement in requirement_rows
        ]

        linked_course_ids = {row["course_id"] for row in course_rows}

        unlinked_courses = [
            course
            for course in (
                self._evaluate_course(attempts[0], attempts)
                for course_id, attempts in attempts_by_course.items()
                if course_id not in linked_course_ids
            )
            if course["status"] == COURSE_COMPLETED
        ]

        return {
            "error": None,
            "progress": progress,
            "requirements": requirements,
            "completed_requirements": sum(
                requirement["status"] == REQUIREMENT_COMPLETED
                for requirement in requirements
            ),
            "unlinked_courses": sorted(
                unlinked_courses,
                key=lambda course: course["course_code"]
            ),
            "warnings": self._build_warnings(
                requirements,
                course_rows,
                progress
            ),
            "disclaimer": self.DISCLAIMER
        }
