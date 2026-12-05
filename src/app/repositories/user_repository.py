from .base_repository import BaseRepository


class UserRepository(BaseRepository):

    def find_by_id(self, user_id):
        query = """
            SELECT user_id, full_name, email, password_hash, role
            FROM Users
            WHERE user_id = %s
        """

        return self.fetch_one(query, (user_id,))

    def find_by_email(self, email):
        query = """
            SELECT user_id, full_name, email, password_hash, role
            FROM Users
            WHERE email = %s
        """

        return self.fetch_one(query, (email,))

    def email_exists(self, email):
        return self.find_by_email(email) is not None