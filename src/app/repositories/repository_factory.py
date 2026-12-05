from .user_repository import UserRepository

from .completed_course_repository import (
    CompletedCourseRepository
)

from .course_repository import CourseRepository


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