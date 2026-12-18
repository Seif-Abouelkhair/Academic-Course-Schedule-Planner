from .base_repository import BaseRepository


class AdminReportRepository(BaseRepository):
    """Read-only aggregates over saved plans; these are not enrollments."""

    def course_demand(self, term_id=None):
        query = """
            SELECT s.term_id, t.term_name, c.course_id, c.course_code,
                   c.course_title, c.is_active AS course_is_active,
                   COUNT(DISTINCT p.plan_id) AS plan_count,
                   COUNT(DISTINCT p.student_id) AS student_count
            FROM PlannedSections ps
            JOIN SemesterPlans p ON p.plan_id = ps.plan_id
            JOIN Sections s ON s.section_id = ps.section_id
                           AND s.term_id = p.term_id
            JOIN Courses c ON c.course_id = s.course_id
            JOIN AcademicTerms t ON t.term_id = s.term_id
        """
        params = ()
        if term_id is not None:
            query += " WHERE s.term_id = %s"
            params = (term_id,)
        query += """
            GROUP BY s.term_id, t.term_name, t.start_date, c.course_id,
                     c.course_code, c.course_title, c.is_active
            ORDER BY t.start_date DESC, c.course_code
        """
        return self.fetch_all(query, params)

    def section_demand(self, term_id=None):
        query = """
            SELECT s.term_id, t.term_name, c.course_code, c.course_title,
                   s.section_id, s.section_number, s.is_active,
                   c.is_active AS course_is_active,
                   COUNT(DISTINCT p.plan_id) AS plan_count,
                   COUNT(DISTINCT p.student_id) AS student_count
            FROM PlannedSections ps
            JOIN SemesterPlans p ON p.plan_id = ps.plan_id
            JOIN Sections s ON s.section_id = ps.section_id
                           AND s.term_id = p.term_id
            JOIN Courses c ON c.course_id = s.course_id
            JOIN AcademicTerms t ON t.term_id = s.term_id
        """
        params = ()
        if term_id is not None:
            query += " WHERE s.term_id = %s"
            params = (term_id,)
        query += """
            GROUP BY s.term_id, t.term_name, t.start_date, c.course_code,
                     c.course_title, c.is_active, s.section_id,
                     s.section_number, s.is_active
            ORDER BY t.start_date DESC, c.course_code, s.section_number
        """
        return self.fetch_all(query, params)
