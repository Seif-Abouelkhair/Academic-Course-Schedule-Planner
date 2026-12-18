from .base_repository import BaseRepository


class CourseRepository(BaseRepository):

    def search_courses(self, filters, include_inactive=False,
                       page=1, per_page=10):

        conditions = ["1 = 1"]
        params = []

        if not include_inactive:
            conditions.append("c.is_active = TRUE")

        keyword = filters.get("q")

        if keyword:

            pattern = f"%{keyword}%"

            conditions.append("""
                (
                    c.course_code LIKE %s
                    OR c.course_title LIKE %s
                    OR c.description LIKE %s
                )
            """)

            params.extend([pattern, pattern, pattern])

        if filters.get("department"):

            conditions.append("c.department = %s")
            params.append(filters["department"])

        if filters.get("min_credits") is not None:

            conditions.append("c.credit_hours >= %s")
            params.append(filters["min_credits"])

        if filters.get("max_credits") is not None:

            conditions.append("c.credit_hours <= %s")
            params.append(filters["max_credits"])

        if filters.get("term_id") is not None:

            conditions.append("""
                EXISTS (
                    SELECT 1
                    FROM Sections s
                    WHERE s.course_id = c.course_id
                    AND s.term_id = %s
                    AND s.is_active = TRUE
                )
            """)

            params.append(filters["term_id"])

        where_clause = " AND ".join(conditions)

        count = self.fetch_one(
            f"""
            SELECT COUNT(*) AS total
            FROM Courses c
            WHERE {where_clause}
            """,
            tuple(params)
        )

        total = count["total"]

        page = min(
            page,
            max(1, (total + per_page - 1) // per_page)
        )

        courses = self.fetch_all(
            f"""
            SELECT
                c.course_id,
                c.course_code,
                c.course_title,
                c.description,
                c.department,
                c.credit_hours,
                c.is_active
            FROM Courses c
            WHERE {where_clause}
            ORDER BY c.course_code
            LIMIT %s OFFSET %s
            """,
            tuple(params + [
                per_page,
                (page - 1) * per_page
            ])
        )

        return courses, total

    def get_departments(self, include_inactive=False):

        query = """
            SELECT DISTINCT department
            FROM Courses
        """

        if not include_inactive:
            query += " WHERE is_active = TRUE"

        query += " ORDER BY department"

        return self.fetch_all(query)

    def get_terms(self):

        return self.fetch_all("""
            SELECT term_id, term_name,
                   start_date, end_date
            FROM AcademicTerms
            ORDER BY start_date DESC
        """)

    def find_course_by_id(self, course_id):

        return self.fetch_one("""
            SELECT course_id, course_code,
                   course_title, description,
                   department, credit_hours,
                   is_active
            FROM Courses
            WHERE course_id = %s
        """, (course_id,))

    def get_prerequisites(self, course_id):

        return self.fetch_all("""
            SELECT
                p.prerequisite_course_id,
                p.minimum_grade,
                c.course_code,
                c.course_title,
                c.is_active
            FROM Prerequisites p
            JOIN Courses c
                ON c.course_id = p.prerequisite_course_id
            WHERE p.course_id = %s AND p.is_active = TRUE
            ORDER BY c.course_code
        """, (course_id,))

    def get_sections(self, course_id, term_id,
                     include_inactive=False):

        query = """
            SELECT
                s.section_id,
                s.section_number,
                s.course_id,
                s.term_id,
                s.instructor,
                s.delivery_mode,
                s.capacity,
                s.available_seats,
                s.is_active,
                t.term_name
            FROM Sections s
            JOIN AcademicTerms t
                ON t.term_id = s.term_id
            WHERE s.course_id = %s
              AND s.term_id = %s
        """

        if not include_inactive:
            query += " AND s.is_active = TRUE"

        query += " ORDER BY s.section_number"

        return self.fetch_all(
            query,
            (course_id, term_id)
        )

    def get_meeting_times(self, section_id):

        return self.fetch_all("""
            SELECT
                meeting_id,
                day_of_week,
                start_time,
                end_time,
                location
            FROM MeetingTimes
            WHERE section_id = %s
            ORDER BY day_of_week, start_time
        """, (section_id,))

    def lock_course(self, course_id):
        return self.fetch_one(
            "SELECT * FROM Courses WHERE course_id = %s FOR UPDATE",
            (course_id,),
        )

    def course_references(self, course_id):
        """Check all references using current (locking) reads."""
        checks = {
            "completed academic records": (
                "SELECT 1 FROM CompletedCourses WHERE course_id = %s LIMIT 1 FOR UPDATE",
                (course_id,),
            ),
            "prerequisite relationships": (
                "SELECT 1 FROM Prerequisites WHERE course_id = %s OR "
                "prerequisite_course_id = %s LIMIT 1 FOR UPDATE",
                (course_id, course_id),
            ),
            "section offerings": (
                "SELECT 1 FROM Sections WHERE course_id = %s LIMIT 1 FOR UPDATE",
                (course_id,),
            ),
            "degree requirements": (
                "SELECT 1 FROM RequirementCourses WHERE course_id = %s LIMIT 1 FOR UPDATE",
                (course_id,),
            ),
        }
        return [name for name, (query, params) in checks.items()
                if self.fetch_one(query, params) is not None]

    def _write_course(self, query, params):
        cursor = self.db.cursor()
        try:
            cursor.execute(query, params)
            return cursor.lastrowid
        finally:
            cursor.close()

    def create_course(self, course):
        return self._write_course(
            """INSERT INTO Courses
               (course_code, course_title, department, credit_hours, description)
               VALUES (%s, %s, %s, %s, %s)""",
            (course.course_code, course.course_title, course.department,
             course.credit_hours, course.description),
        )

    def update_course(self, course_id, course):
        self._write_course(
            """UPDATE Courses SET course_code = %s, course_title = %s,
               department = %s, credit_hours = %s, description = %s
               WHERE course_id = %s""",
            (course.course_code, course.course_title, course.department,
             course.credit_hours, course.description, course_id),
        )

    def set_course_active(self, course_id, active):
        self._write_course(
            "UPDATE Courses SET is_active = %s WHERE course_id = %s",
            (active, course_id),
        )

    def delete_course(self, course_id):
        self._write_course("DELETE FROM Courses WHERE course_id = %s", (course_id,))
