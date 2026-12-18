from .base_repository import BaseRepository


class PrerequisiteRepository(BaseRepository):
    def courses(self, lock=False):
        sql = "SELECT course_id,course_code,course_title FROM Courses ORDER BY course_id"
        if lock:
            sql += " FOR UPDATE"
        return self.fetch_all(sql)

    def relationships(self, lock=False):
        if lock:
            return self.fetch_all("SELECT * FROM Prerequisites ORDER BY course_id,prerequisite_course_id FOR UPDATE")
        return self.fetch_all(
            """SELECT p.*, c.course_code, c.course_title, r.course_code AS prerequisite_code,
               r.course_title AS prerequisite_title FROM Prerequisites p
               JOIN Courses c ON c.course_id=p.course_id
               JOIN Courses r ON r.course_id=p.prerequisite_course_id
               ORDER BY c.course_code,r.course_code"""
        )

    def get(self, course_id, prerequisite_id):
        return self.fetch_one(
            "SELECT * FROM Prerequisites WHERE course_id=%s AND prerequisite_course_id=%s",
            (course_id, prerequisite_id),
        )

    def save(self, course_id, prerequisite_id, minimum_grade, active, create):
        cursor = self.db.cursor()
        try:
            if create:
                cursor.execute(
                    """INSERT INTO Prerequisites (course_id,prerequisite_course_id,
                       minimum_grade,is_active) VALUES (%s,%s,%s,%s)""",
                    (course_id, prerequisite_id, minimum_grade, active),
                )
            else:
                cursor.execute(
                    """UPDATE Prerequisites SET minimum_grade=%s,is_active=%s
                       WHERE course_id=%s AND prerequisite_course_id=%s""",
                    (minimum_grade, active, course_id, prerequisite_id),
                )
        finally:
            cursor.close()
