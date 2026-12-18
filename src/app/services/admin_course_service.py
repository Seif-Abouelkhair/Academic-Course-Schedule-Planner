import re

from mysql.connector import Error

from ..models.course import Course
from ..repositories.repository_factory import RepositoryFactory
from .course_service import CourseService


class CourseAdminError(ValueError):
    """A safe validation or conflict message for administration forms."""


class CourseNotFound(CourseAdminError):
    pass


class AdminCourseService:
    def __init__(self, repository=None):
        self.repository = repository or RepositoryFactory.create_course_repository()

    def catalog(self, arguments):
        return CourseService(self.repository).get_catalog(arguments, include_inactive=True)

    def get_course(self, course_id):
        course = self.repository.find_course_by_id(course_id)
        if course is None:
            raise CourseNotFound("Course not found.")
        return course

    @staticmethod
    def validate(form):
        fields = {}
        for key, label, limit in (
            ("course_code", "Course code", 20),
            ("course_title", "Title", 150),
            ("department", "Department", 100),
        ):
            value = str(form.get(key) or "").strip()
            if key == "course_code":
                value = value.upper()
            if not value or len(value) > limit:
                raise CourseAdminError(f"{label} is required (maximum {limit} characters).")
            fields[key] = value

        credits = str(form.get("credit_hours") or "").strip()
        if not re.fullmatch(r"[0-9]{1,10}", credits) or not 1 <= int(credits) <= 2147483647:
            raise CourseAdminError("Credit hours must be a positive whole number.")

        description = str(form.get("description") or "").strip()
        if len(description.encode("utf-8")) > 65535:
            raise CourseAdminError("Description exceeds the permitted length.")
        return Course(**fields, credit_hours=int(credits), description=description or None)

    def _locked_course(self, course_id):
        row = self.repository.lock_course(course_id)
        if row is None:
            raise CourseNotFound("Course not found.")
        return row

    def create(self, form):
        course = self.validate(form)
        try:
            with self.repository.transaction():
                return self.repository.create_course(course)
        except Error as exc:
            if exc.errno == 1062:
                raise CourseAdminError("Course code already exists.") from exc
            raise

    def update(self, course_id, form):
        course = self.validate(form)
        try:
            with self.repository.transaction():
                existing = self._locked_course(course_id)
                if existing["credit_hours"] != course.credit_hours:
                    references = self.repository.course_references(course_id)
                    if "completed academic records" in references:
                        raise CourseAdminError(
                            "Credit hours cannot change while completed academic records "
                            "reference this course."
                        )
                self.repository.update_course(course_id, course)
        except Error as exc:
            if exc.errno == 1062:
                raise CourseAdminError("Course code already exists.") from exc
            raise

    def set_active(self, course_id, action, confirmed):
        if action not in ("activate", "deactivate"):
            raise CourseAdminError("Invalid course status action.")
        if action == "deactivate" and confirmed != "yes":
            raise CourseAdminError("Confirm deactivation first.")
        with self.repository.transaction():
            self._locked_course(course_id)
            self.repository.set_course_active(course_id, action == "activate")

    def delete(self, course_id, confirmed):
        if confirmed != "yes":
            raise CourseAdminError("Confirm deletion first.")
        try:
            with self.repository.transaction():
                self._locked_course(course_id)
                references = self.repository.course_references(course_id)
                if references:
                    raise CourseAdminError(
                        "Course is referenced by " + ", ".join(references)
                        + ". Deactivate it instead."
                    )
                self.repository.delete_course(course_id)
        except Error as exc:
            if exc.errno == 1451:
                raise CourseAdminError("Course is referenced. Deactivate it instead.") from exc
            raise
