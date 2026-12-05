from .user_repository import UserRepository

from .completed_course_repository import (
    CompletedCourseRepository
)


class RepositoryFactory:

    @staticmethod
    def create_user_repository():

        return UserRepository()

    @staticmethod
    def create_completed_course_repository():

        return CompletedCourseRepository()