from .base_repository import BaseRepository
from ..models.completed_course import CompletedCourse


class CompletedCourseRepository(BaseRepository):

    # Retrieve all academic records belonging to a student
    def find_by_student_id(self, student_id):

        query = """
            SELECT
                cc.completed_course_id,
                cc.student_id,
                cc.course_id,
                cc.term_id,
                cc.grade,
                cc.earned_credits,
                c.course_code,
                c.course_title,
                c.credit_hours,
                t.term_name,
                t.start_date,
                t.end_date,
                ge.earns_credit AS configured_earns_credit
            FROM CompletedCourses AS cc
            INNER JOIN Courses AS c
                ON cc.course_id = c.course_id
            INNER JOIN AcademicTerms AS t
                ON cc.term_id = t.term_id
            LEFT JOIN GradeScaleEntries AS ge
                ON ge.scale_id = (
                    SELECT CASE WHEN COUNT(*) = 1 THEN MIN(scale_id) ELSE NULL END
                    FROM GradeScales WHERE is_active = 1
                )
                AND ge.letter_grade = UPPER(TRIM(cc.grade))
            WHERE cc.student_id = %s
            ORDER BY
                t.start_date DESC,
                c.course_code ASC
        """

        return self.fetch_all(query, (student_id,))

    # Retrieve a specific record owned by a student
    def find_by_id(self, completed_course_id, student_id):

        query = """
            SELECT
                cc.completed_course_id,
                cc.student_id,
                cc.course_id,
                cc.term_id,
                cc.grade,
                cc.earned_credits,
                c.course_code,
                c.course_title,
                c.credit_hours,
                t.term_name
            FROM CompletedCourses AS cc
            INNER JOIN Courses AS c
                ON cc.course_id = c.course_id
            INNER JOIN AcademicTerms AS t
                ON cc.term_id = t.term_id
            WHERE cc.completed_course_id = %s
                AND cc.student_id = %s
        """

        return self.fetch_one(
            query,
            (completed_course_id, student_id)
        )

    # Check for duplicate course attempts
    def attempt_exists(
        self,
        student_id,
        course_id,
        term_id,
        exclude_record_id=None
    ):

        query = """
            SELECT completed_course_id
            FROM CompletedCourses
            WHERE student_id = %s
                AND course_id = %s
                AND term_id = %s
        """

        params = [
            student_id,
            course_id,
            term_id
        ]

        if exclude_record_id is not None:

            query += """
                AND completed_course_id != %s
            """

            params.append(exclude_record_id)

        return self.fetch_one(
            query,
            tuple(params)
        ) is not None

    # Retrieve courses for academic history entry
    def get_courses(self):

        query = """
            SELECT
                course_id,
                course_code,
                course_title,
                credit_hours,
                is_active
            FROM Courses
            ORDER BY course_code ASC
        """

        return self.fetch_all(query)

    # Retrieve a specific course
    def find_course_by_id(self, course_id, lock=False):

        query = """
            SELECT
                course_id,
                course_code,
                course_title,
                credit_hours,
                is_active
            FROM Courses
            WHERE course_id = %s
        """
        if lock:
            query += " FOR SHARE"

        return self.fetch_one(query, (course_id,))

    # Retrieve academic terms
    def get_academic_terms(self):

        query = """
            SELECT
                term_id,
                term_name,
                start_date,
                end_date
            FROM AcademicTerms
            ORDER BY start_date DESC
        """

        return self.fetch_all(query)

    # Retrieve a specific academic term
    def find_term_by_id(self, term_id):

        query = """
            SELECT
                term_id,
                term_name,
                start_date,
                end_date
            FROM AcademicTerms
            WHERE term_id = %s
        """

        return self.fetch_one(query, (term_id,))

    # Retrieve active grading scales
    def get_active_grade_scales(self, lock=False):

        query = """
            SELECT
                scale_id,
                scale_name,
                description,
                repeat_policy
            FROM GradeScales
            WHERE is_active = 1
            ORDER BY scale_id ASC
        """
        if lock:
            query += " FOR SHARE"

        return self.fetch_all(query)

    # Retrieve grades from a configured grading scale
    def get_grade_entries(self, scale_id, lock=False):

        query = """
            SELECT
                entry_id,
                scale_id,
                letter_grade,
                grade_points,
                min_percentage,
                max_percentage,
                include_in_gpa,
                earns_credit
            FROM GradeScaleEntries
            WHERE scale_id = %s
            ORDER BY
                grade_points DESC,
                min_percentage DESC
        """
        if lock:
            query += " FOR SHARE"

        return self.fetch_all(query, (scale_id,))

    # Retrieve a specific grade from a grading scale
    def find_grade(self, scale_id, letter_grade):

        query = """
            SELECT
                entry_id,
                scale_id,
                letter_grade,
                grade_points
            FROM GradeScaleEntries
            WHERE scale_id = %s
                AND letter_grade = %s
        """

        return self.fetch_one(
            query,
            (scale_id, letter_grade)
        )

    # Retrieve degree credit-hour requirements
    def get_program_requirements(self, student_id):

        query = """
            SELECT
                ap.program_id,
                ap.program_name,
                ap.required_credit_hours
            FROM Students AS s
            INNER JOIN AcademicPrograms AS ap
                ON s.program_id = ap.program_id
            WHERE s.student_id = %s
        """

        return self.fetch_one(query, (student_id,))

    # Create a completed-course record
    def create(self, record: CompletedCourse):

        query = """
            INSERT INTO CompletedCourses (
                student_id,
                course_id,
                term_id,
                grade,
                earned_credits
            )
            VALUES (%s, %s, %s, %s, %s)
        """

        params = (
            record.student_id,
            record.course_id,
            record.term_id,
            record.grade,
            record.earned_credits
        )

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(query, params)

            completed_course_id = cursor.lastrowid

            db.commit()

            return completed_course_id

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # Update a record belonging to the authenticated student
    def update(self, record: CompletedCourse):

        query = """
            UPDATE CompletedCourses
            SET
                course_id = %s,
                term_id = %s,
                grade = %s,
                earned_credits = %s
            WHERE completed_course_id = %s
                AND student_id = %s
        """

        params = (
            record.course_id,
            record.term_id,
            record.grade,
            record.earned_credits,
            record.completed_course_id,
            record.student_id
        )

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(query, params)

            affected_rows = cursor.rowcount

            db.commit()

            return affected_rows

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # Delete a record belonging to the authenticated student
    def delete(self, completed_course_id, student_id):

        query = """
            DELETE FROM CompletedCourses
            WHERE completed_course_id = %s
                AND student_id = %s
        """

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(
                query,
                (completed_course_id, student_id)
            )

            affected_rows = cursor.rowcount

            db.commit()

            return affected_rows

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()