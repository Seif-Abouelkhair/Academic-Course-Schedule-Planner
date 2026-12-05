from .user_repository import UserRepository


class RepositoryFactory:

    @staticmethod
    def create_user_repository():
        return UserRepository()