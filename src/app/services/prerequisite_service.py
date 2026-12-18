from decimal import Decimal

from ..repositories.repository_factory import RepositoryFactory


class PrerequisiteService:

    def __init__(self, course_repository=None,
                 completed_course_repository=None):

        self.course_repository = (
            course_repository
            or RepositoryFactory.create_course_repository()
        )

        self.completed_course_repository = (
            completed_course_repository
            or RepositoryFactory.create_completed_course_repository()
        )

    def check_eligibility(self, student_id, course_id):

        satisfied = []
        unsatisfied = []
        unverified = []

        course = self.course_repository.find_course_by_id(
            course_id
        )

        if not course or not course["is_active"]:

            return {
                "eligible": False,
                "status": "unverified",
                "satisfied": [],
                "unsatisfied": [],
                "unverified": [],
                "message": "Course is unavailable or inactive."
            }

        prerequisites = (
            self.course_repository.get_prerequisites(course_id)
        )

        records = (
            self.completed_course_repository.find_by_student_id(
                student_id
            )
        )

        scales = (
            self.completed_course_repository.get_active_grade_scales()
        )

        grade_points = {}
        earns_credit = {}

        if len(scales) == 1:

            entries = (
                self.completed_course_repository.get_grade_entries(
                    scales[0]["scale_id"]
                )
            )

            grade_points = {
                entry["letter_grade"].strip().upper():
                Decimal(str(entry["grade_points"]))
                for entry in entries
            }
            earns_credit = {
                entry["letter_grade"].strip().upper(): bool(entry.get(
                    "earns_credit",
                    entry["letter_grade"].strip().upper() != "F"
                    and Decimal(str(entry["grade_points"])) > 0
                )) for entry in entries
            }

        for prerequisite in prerequisites:

            prerequisite_id = prerequisite[
                "prerequisite_course_id"
            ]

            minimum_grade = (
                prerequisite.get("minimum_grade") or ""
            ).strip().upper()

            item = {
                "course_id": prerequisite_id,
                "course_code": prerequisite["course_code"],
                "course_title": prerequisite["course_title"],
                "minimum_grade": minimum_grade or None
            }

            attempts = [
                record for record in records
                if record["course_id"] == prerequisite_id
            ]

            if not attempts:

                item["reason"] = (
                    "No completed course record found. "
                    "Academic history requires confirmation."
                )

                unverified.append(item)
                continue

            if not grade_points:

                item["reason"] = (
                    "A valid grading scale is unavailable."
                )

                unverified.append(item)
                continue

            if minimum_grade and minimum_grade not in grade_points:

                item["reason"] = (
                    "Minimum prerequisite grade is not configured."
                )

                unverified.append(item)
                continue

            valid_attempts = []
            unknown_attempt = False

            for attempt in attempts:

                grade = (
                    attempt.get("grade") or ""
                ).strip().upper()

                if grade not in grade_points:
                    unknown_attempt = True
                    continue

                earned = attempt.get("earned_credits")

                if earned is None:
                    unknown_attempt = True
                    continue

                points = grade_points[grade]

                if not earns_credit[grade]:
                    continue

                if earned <= 0 or earned > attempt["credit_hours"]:
                    unknown_attempt = True
                    continue

                valid_attempts.append((points, grade))

            if valid_attempts:

                best_points, best_grade = max(valid_attempts)

                item["recorded_grade"] = best_grade

                if (
                    not minimum_grade
                    or best_points >= grade_points[minimum_grade]
                ):

                    item["reason"] = "Prerequisite satisfied."
                    satisfied.append(item)
                    continue

            if unknown_attempt:

                item["reason"] = (
                    "Incomplete or unsupported academic record."
                )

                unverified.append(item)

            else:

                item["reason"] = (
                    "Recorded attempts do not satisfy "
                    "the prerequisite grade requirement."
                )

                unsatisfied.append(item)

        if unsatisfied:

            status = "ineligible"
            message = "One or more prerequisites are not satisfied."

        elif unverified:

            status = "unverified"
            message = "Prerequisite eligibility requires confirmation."

        else:

            status = "eligible"
            message = "All recorded prerequisites are satisfied."

        return {
            "eligible": status == "eligible",
            "status": status,
            "satisfied": satisfied,
            "unsatisfied": unsatisfied,
            "unverified": unverified,
            "message": message
        }