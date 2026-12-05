from ..database import get_db


class BaseRepository:

    @property
    def db(self):
        return get_db()

    def fetch_one(self, query, params=()):
        cursor = self.db.cursor(dictionary=True)

        try:
            cursor.execute(query, params)
            return cursor.fetchone()
        finally:
            cursor.close()

    def fetch_all(self, query, params=()):
        cursor = self.db.cursor(dictionary=True)

        try:
            cursor.execute(query, params)
            return cursor.fetchall()
        finally:
            cursor.close()