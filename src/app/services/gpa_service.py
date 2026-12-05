from decimal import Decimal, ROUND_HALF_UP

from ..repositories.repository_factory import (
    RepositoryFactory
)


class GPAService:

    REPEAT_COURSE_POLICY = "Include all graded attempts"

    def __init__(self):

        self.completed_course_repository = (
            RepositoryFactory
            .create_completed_course_repository()
        )

    # Retrieve the currently configured grading scale
    def get_grading_scale(self):

        scales = (
            self.completed_course_repository
            .get_active_grade_scales()
        )

        if not scales:

            return None, "No active grading scale is configured."

        if len(scales) > 1:

            return None, (
                "Multiple active grading scales are configured."
            )

        scale = scales[0]

        entries = (
            self.completed_course_repository
            .get_grade_entries(scale["scale_id"])
        )

        if not entries:

            return None, (
                "The active grading scale has no grade entries."
            )

        grade_points = {
            entry["letter_grade"].strip().upper():
                Decimal(str(entry["grade_points"]))
            for entry in entries
        }

        return {
            "scale_id": scale["scale_id"],
            "scale_name": scale["scale_name"],
            "description": scale["description"],
            "grade_points": grade_points
        }, None

    # Calculate GPA using credit-weighted grade points
    def calculate_gpa(self, records, grade_points):

        total_quality_points = Decimal("0.00")
        total_credit_hours = 0
        included_courses = 0
        excluded_courses = []

        for record in records:

            grade = str(
                record.get("grade") or ""
            ).strip().upper()

            credit_hours = record["credit_hours"]

            if grade not in grade_points:

                excluded_courses.append({
                    "completed_course_id":
                        record["completed_course_id"],
                    "course_code":
                        record["course_code"],
                    "grade": grade,
                    "reason": (
                        "Missing or unsupported grade."
                    )
                })

                continue

            if credit_hours <= 0:

                excluded_courses.append({
                    "completed_course_id":
                        record["completed_course_id"],
                    "course_code":
                        record["course_code"],
                    "grade": grade,
                    "reason": "Invalid credit hours."
                })

                continue

            points = Decimal(
                str(grade_points[grade])
            )

            quality_points = (
                points * Decimal(credit_hours)
            )

            total_quality_points += quality_points
            total_credit_hours += credit_hours
            included_courses += 1

        if total_credit_hours == 0:

            gpa = None

        else:

            gpa = (
                total_quality_points
                / Decimal(total_credit_hours)
            ).quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP
            )

        return {
            "gpa": gpa,
            "total_quality_points":
                total_quality_points,
            "total_credit_hours":
                total_credit_hours,
            "included_courses":
                included_courses,
            "excluded_courses":
                excluded_courses
        }

    # Calculate GPA for one academic term
    def calculate_semester_gpa(
        self,
        student_id,
        term_id
    ):

        records = (
            self.completed_course_repository
            .find_by_student_id(student_id)
        )

        semester_records = [
            record
            for record in records
            if record["term_id"] == term_id
        ]

        scale, error = self.get_grading_scale()

        if error:

            return {
                "gpa": None,
                "error": error
            }

        result = self.calculate_gpa(
            semester_records,
            scale["grade_points"]
        )

        result["term_id"] = term_id
        result["scale_name"] = scale["scale_name"]
        result["error"] = None

        return result

    # Calculate cumulative GPA
    def calculate_cumulative_gpa(
        self,
        student_id
    ):

        records = (
            self.completed_course_repository
            .find_by_student_id(student_id)
        )

        scale, error = self.get_grading_scale()

        if error:

            return {
                "gpa": None,
                "error": error
            }

        result = self.calculate_gpa(
            records,
            scale["grade_points"]
        )

        result["scale_name"] = scale["scale_name"]

        result["repeat_course_policy"] = (
            self.REPEAT_COURSE_POLICY
        )

        result["error"] = None

        return result

    # Calculate GPA for every recorded academic term
    def calculate_all_semester_gpas(
        self,
        student_id
    ):

        records = (
            self.completed_course_repository
            .find_by_student_id(student_id)
        )

        scale, error = self.get_grading_scale()

        if error:

            return {
                "semesters": [],
                "error": error
            }

        grouped_records = {}

        for record in records:

            term_id = record["term_id"]

            if term_id not in grouped_records:

                grouped_records[term_id] = []

            grouped_records[term_id].append(record)

        semesters = []

        for term_id, term_records in (
            grouped_records.items()
        ):

            result = self.calculate_gpa(
                term_records,
                scale["grade_points"]
            )

            result["term_id"] = term_id

            result["term_name"] = (
                term_records[0]["term_name"]
            )

            result["scale_name"] = (
                scale["scale_name"]
            )

            semesters.append(result)

        return {
            "semesters": semesters,
            "error": None
        }