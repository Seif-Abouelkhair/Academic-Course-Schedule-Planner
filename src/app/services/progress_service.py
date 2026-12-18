from decimal import Decimal, ROUND_HALF_UP

from ..repositories.repository_factory import (
    RepositoryFactory
)


class ProgressService:

    CREDIT_POLICY = (
        "Earned credits are counted once per passed course."
    )

    def __init__(self):

        self.completed_course_repository = (
            RepositoryFactory
            .create_completed_course_repository()
        )

    # Calculate academic credit statistics
    def calculate_credit_statistics(self, records):

        total_attempts = len(records)

        attempted_credit_hours = 0

        passed_attempts = 0
        failed_attempts = 0

        earned_credits_by_course = {}

        attempted_course_ids = set()

        unverified_attempts = []

        for record in records:

            course_id = record["course_id"]

            grade = str(
                record.get("grade") or ""
            ).strip().upper()

            credit_hours = record["credit_hours"]

            earned_credits = record["earned_credits"]

            attempted_course_ids.add(course_id)

            attempted_credit_hours += credit_hours

            # Real repository rows carry the configured passing rule.
            # Older callers without that field retain the Phase 4 policy.
            earns_credit = record.get("configured_earns_credit", grade != "F")
            if earns_credit is not None and not earns_credit and earned_credits == 0:
                failed_attempts += 1
                continue

            if (
                not grade
                or earns_credit is None
                or not earns_credit
                or earned_credits is None
                or earned_credits <= 0
                or earned_credits > credit_hours
            ):

                unverified_attempts.append(
                    record["completed_course_id"]
                )

                continue

            passed_attempts += 1

            previous_credits = (
                earned_credits_by_course.get(
                    course_id,
                    0
                )
            )

            earned_credits_by_course[course_id] = max(
                previous_credits,
                earned_credits
            )

        total_earned_credits = sum(
            earned_credits_by_course.values()
        )

        completed_courses = len(
            earned_credits_by_course
        )

        repeated_attempts = (
            total_attempts
            - len(attempted_course_ids)
        )

        return {
            "total_attempts": total_attempts,
            "unique_attempted_courses":
                len(attempted_course_ids),
            "completed_courses": completed_courses,
            "passed_attempts": passed_attempts,
            "failed_attempts": failed_attempts,
            "repeated_attempts": repeated_attempts,
            "attempted_credit_hours":
                attempted_credit_hours,
            "earned_credit_hours":
                total_earned_credits,
            "unverified_attempts":
                unverified_attempts
        }

    # Calculate credit-hour completion percentage
    def calculate_progress_percentage(
        self,
        earned_credits,
        required_credits
    ):

        if required_credits <= 0:

            return None

        percentage = (
            Decimal(earned_credits)
            / Decimal(required_credits)
            * Decimal("100")
        )

        percentage = min(
            Decimal("100"),
            max(Decimal("0"), percentage)
        )

        return percentage.quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP
        )

    # Retrieve the student's current academic progress
    def get_academic_progress(self, student_id):

        program = (
            self.completed_course_repository
            .get_program_requirements(student_id)
        )

        if program is None:

            return {
                "error": (
                    "Student academic program "
                    "information is unavailable."
                )
            }

        records = (
            self.completed_course_repository
            .find_by_student_id(student_id)
        )

        statistics = (
            self.calculate_credit_statistics(records)
        )

        required_credits = (
            program["required_credit_hours"]
        )

        earned_credits = (
            statistics["earned_credit_hours"]
        )

        if required_credits <= 0:

            remaining_credits = None

            progress_percentage = None

            warning = (
                "Required credit hours are not "
                "configured correctly."
            )

        else:

            remaining_credits = max(
                required_credits - earned_credits,
                0
            )

            progress_percentage = (
                self.calculate_progress_percentage(
                    earned_credits,
                    required_credits
                )
            )

            warning = None

        statistics.update({
            "student_id": student_id,
            "program_id": program["program_id"],
            "program_name": program["program_name"],
            "required_credit_hours": required_credits,
            "remaining_credit_hours": remaining_credits,
            "progress_percentage": progress_percentage,
            "credit_policy": self.CREDIT_POLICY,
            "is_estimate": True,
            "warning": warning,
            "error": None
        })

        return statistics