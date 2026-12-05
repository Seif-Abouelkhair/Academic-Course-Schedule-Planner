from .user_repository import UserRepository

from .completed_course_repository import (
    CompletedCourseRepository
)

from .course_repository import CourseRepository


from .semester_plan_repository import SemesterPlanRepository
from .section_repository import SectionRepository


class RepositoryFactory:

    @staticmethod
    def create_user_repository():

        return UserRepository()

    @staticmethod
    def create_completed_course_repository():

        return CompletedCourseRepository()

    @staticmethod
    def create_course_repository():

        return CourseRepository()

    @staticmethod
    def create_semester_plan_repository():
        return SemesterPlanRepository()

    @staticmethod
    def create_section_repository():
        return SectionRepository()
