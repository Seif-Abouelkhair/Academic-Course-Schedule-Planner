from .base_repository import BaseRepository


class DegreeRequirementRepository(BaseRepository):

    # FR-22: Requirement groups configured for an academic program
    def find_by_program_id(self, program_id):

        query = """
            SELECT
                requirement_id,
                requirement_name,
                required_credit_hours
            FROM DegreeRequirements
            WHERE program_id = %s
            ORDER BY requirement_id ASC
        """

        return self.fetch_all(query, (program_id,))

    # FR-22: Courses linked to every requirement of a program
    def find_courses_by_program_id(self, program_id):

        query = """
            SELECT
                rc.requirement_id,
                c.course_id,
                c.course_code,
                c.course_title,
                c.credit_hours,
                c.is_active
            FROM RequirementCourses AS rc
            INNER JOIN DegreeRequirements AS dr
                ON rc.requirement_id = dr.requirement_id
            INNER JOIN Courses AS c
                ON rc.course_id = c.course_id
            WHERE dr.program_id = %s
            ORDER BY
                rc.requirement_id ASC,
                c.course_code ASC
        """

        return self.fetch_all(query, (program_id,))
