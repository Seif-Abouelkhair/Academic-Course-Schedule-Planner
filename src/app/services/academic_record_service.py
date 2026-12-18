from mysql.connector.errors import IntegrityError

from ..models.completed_course import CompletedCourse
from ..repositories.repository_factory import RepositoryFactory

from .gpa_service import GPAService
from .progress_service import ProgressService


class AcademicRecordService:

    def __init__(self):

        self.completed_course_repository = (
            RepositoryFactory
            .create_completed_course_repository()
        )

        self.gpa_service = GPAService()

        self.progress_service = ProgressService()

    # Retrieve a student's academic history
    def get_completed_courses(self, student_id):

        return (
            self.completed_course_repository
            .find_by_student_id(student_id)
        )

    # Retrieve a specific record owned by the student
    def get_completed_course(
        self,
        student_id,
        completed_course_id
    ):

        return (
            self.completed_course_repository
            .find_by_id(
                completed_course_id,
                student_id
            )
        )

    # Retrieve available form options
    def get_form_options(self):

        courses = (
            self.completed_course_repository
            .get_courses()
        )

        terms = (
            self.completed_course_repository
            .get_academic_terms()
        )

        scale, error = (
            self.gpa_service.get_grading_scale()
        )

        grades = []

        if scale is not None:

            grades = list(
                scale["grade_points"].keys()
            )

        return {
            "courses": courses,
            "terms": terms,
            "grades": grades,
            "scale_name": (
                scale["scale_name"]
                if scale is not None
                else None
            ),
            "error": error
        }

    # Validate academic record information
    def validate_record(
        self,
        student_id,
        course_id,
        term_id,
        grade,
        exclude_record_id=None,
        lock_policy=False
    ):

        errors = []

        course = None
        term = None

        grade = str(
            grade or ""
        ).strip().upper()

        # On writes, lock the active grading policy before the course row.
        # The shared course lock prevents an administrator changing its credit
        # hours between validation and the record's INSERT/UPDATE commit.
        if lock_policy:
            scale, scale_error = self.gpa_service.get_grading_scale(lock=True)

        # Validate course
        try:

            course_id = int(course_id)

            if course_id <= 0:

                raise ValueError

            course = (
                self.completed_course_repository.find_course_by_id(course_id, lock=True)
                if lock_policy
                else self.completed_course_repository.find_course_by_id(course_id)
            )

            if course is None:

                errors.append(
                    "Selected course does not exist."
                )

        except (ValueError, TypeError):

            errors.append(
                "Please select a valid course."
            )

        # Validate academic term
        try:

            term_id = int(term_id)

            if term_id <= 0:

                raise ValueError

            term = (
                self.completed_course_repository
                .find_term_by_id(term_id)
            )

            if term is None:

                errors.append(
                    "Selected academic term does not exist."
                )

        except (ValueError, TypeError):

            errors.append(
                "Please select a valid academic term."
            )

        # Validate configured grading scale
        if not lock_policy:
            scale, scale_error = self.gpa_service.get_grading_scale()

        if scale_error:

            errors.append(scale_error)

        elif not grade:

            errors.append(
                "Please select a grade."
            )

        elif grade not in scale["grade_points"]:

            errors.append(
                "Selected grade is not valid "
                "for the configured grading scale."
            )

        # Check for duplicate course attempts
        if course is not None and term is not None:

            duplicate = (
                self.completed_course_repository
                .attempt_exists(
                    student_id,
                    course_id,
                    term_id,
                    exclude_record_id
                )
            )

            if duplicate:

                errors.append(
                    "A record for this course and "
                    "academic term already exists."
                )

        if errors:

            return None, errors

        # Calculate earned credits on the server
        if not scale.get("earns_credit", {}).get(grade, grade != "F"):

            earned_credits = 0

        else:

            earned_credits = course["credit_hours"]

        record = CompletedCourse(
            completed_course_id=exclude_record_id,
            student_id=student_id,
            course_id=course_id,
            term_id=term_id,
            grade=grade,
            earned_credits=earned_credits
        )

        return record, []

    # Add a completed-course record
    def add_completed_course(
        self,
        student_id,
        course_id,
        term_id,
        grade
    ):

        record, errors = self.validate_record(
            student_id,
            course_id,
            term_id,
            grade,
            lock_policy=True
        )

        if errors:

            return False, errors

        try:

            self.completed_course_repository.create(
                record
            )

        except IntegrityError:

            return False, [
                "The academic record could not be "
                "saved because it is duplicated "
                "or contains invalid information."
            ]

        return True, [
            "Completed course added successfully."
        ]

    # Update an existing completed-course record
    def update_completed_course(
        self,
        student_id,
        completed_course_id,
        course_id,
        term_id,
        grade
    ):

        existing_record = self.get_completed_course(
            student_id,
            completed_course_id
        )

        if existing_record is None:

            return False, [
                "Academic record was not found."
            ]

        record, errors = self.validate_record(
            student_id,
            course_id,
            term_id,
            grade,
            exclude_record_id=completed_course_id,
            lock_policy=True
        )

        if errors:

            return False, errors

        try:

            affected_rows = (
                self.completed_course_repository
                .update(record)
            )

        except IntegrityError:

            return False, [
                "The academic record could not be "
                "updated because it is duplicated "
                "or contains invalid information."
            ]

        if affected_rows == 0:

            current_record = (
                self.get_completed_course(
                    student_id,
                    completed_course_id
                )
            )

            if current_record is None:

                return False, [
                    "Academic record was not found."
                ]

            return True, [
                "No changes were necessary."
            ]

        return True, [
            "Completed course updated successfully."
        ]

    # Delete an existing completed-course record
    def delete_completed_course(
        self,
        student_id,
        completed_course_id
    ):

        existing_record = self.get_completed_course(
            student_id,
            completed_course_id
        )

        if existing_record is None:

            return False, [
                "Academic record was not found."
            ]

        try:

            affected_rows = (
                self.completed_course_repository
                .delete(
                    completed_course_id,
                    student_id
                )
            )

        except IntegrityError:

            return False, [
                "The academic record could not "
                "be deleted."
            ]

        if affected_rows == 0:

            return False, [
                "Academic record was not found."
            ]

        return True, [
            "Completed course deleted successfully."
        ]

    # Retrieve current academic records and statistics
    def get_academic_summary(self, student_id):

        records = self.get_completed_courses(
            student_id
        )

        cumulative_gpa = (
            self.gpa_service
            .calculate_cumulative_gpa(student_id)
        )

        semester_gpas = (
            self.gpa_service
            .calculate_all_semester_gpas(student_id)
        )

        progress = (
            self.progress_service
            .get_academic_progress(student_id)
        )

        return {
            "records": records,
            "cumulative_gpa": cumulative_gpa,
            "semester_gpas": semester_gpas,
            "progress": progress,
            "is_estimate": True
        }

    def get_semester_selection(self, student_id, term_value):
        terms = self.completed_course_repository.get_academic_terms()
        result = {"terms": terms, "selected_term": None, "result": None, "error": None}
        if term_value is None or term_value == "":
            return result
        try:
            term_id = int(term_value)
        except (TypeError, ValueError):
            term_id = None
        term = next((term for term in terms if term["term_id"] == term_id), None)
        if term is None:
            result["error"] = "Select a valid academic term."
            return result
        result["selected_term"] = term
        result["result"] = self.gpa_service.calculate_semester_gpa(student_id, term_id)
        return result
