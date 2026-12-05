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

        return courses, count["total"]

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