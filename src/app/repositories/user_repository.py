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

    # FR-03: Retrieve authenticated student identity
    def find_student_by_user_id(self, user_id):
        query = """
            SELECT
                s.student_id,
                s.user_id,
                s.program_id,
                s.student_number,
                p.program_name
            FROM Students AS s
            INNER JOIN Users AS u
                ON s.user_id = u.user_id
            INNER JOIN AcademicPrograms AS p
                ON s.program_id = p.program_id
            WHERE s.user_id = %s
                AND u.role = 'student'
        """

        return self.fetch_one(query, (user_id,))

    # FR-03: Retrieve authenticated administrator identity
    def find_admin_by_user_id(self, user_id):
        query = """
            SELECT a.*
            FROM Administrators AS a
            INNER JOIN Users AS u
                ON a.user_id = u.user_id
            WHERE a.user_id = %s
                AND u.role = 'admin'
        """

        return self.fetch_one(query, (user_id,))

    def email_exists(self, email):
        return self.find_by_email(email) is not None

    def get_academic_programs(self):
        query = """
            SELECT program_id, program_name
            FROM AcademicPrograms
            ORDER BY program_name
        """

        return self.fetch_all(query)

    def student_number_exists(self, student_number):
        query = """
            SELECT student_id
            FROM Students
            WHERE student_number = %s
        """

        return self.fetch_one(query, (student_number,)) is not None

    def program_exists(self, program_id):
        query = """
            SELECT program_id
            FROM AcademicPrograms
            WHERE program_id = %s
        """

        return self.fetch_one(query, (program_id,)) is not None

    def create_student(
        self,
        full_name,
        email,
        password_hash,
        student_number,
        program_id
    ):
        db = self.db
        cursor = db.cursor()

        try:
            user_query = """
                INSERT INTO Users
                    (full_name, email, password_hash, role)
                VALUES (%s, %s, %s, 'student')
            """

            cursor.execute(
                user_query,
                (full_name, email, password_hash)
            )

            user_id = cursor.lastrowid

            student_query = """
                INSERT INTO Students
                    (user_id, program_id, student_number)
                VALUES (%s, %s, %s)
            """

            cursor.execute(
                student_query,
                (user_id, program_id, student_number)
            )

            db.commit()

            return user_id

        except Exception:
            db.rollback()
            raise

        finally:
            cursor.close()