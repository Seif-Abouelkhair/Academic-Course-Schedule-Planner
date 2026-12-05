from .base_repository import BaseRepository


SECTION_COLUMNS = """
    s.section_id,
    s.course_id,
    s.term_id,
    s.section_number,
    s.instructor,
    s.capacity,
    s.available_seats,
    s.is_active,
    c.course_code,
    c.course_title,
    c.credit_hours,
    c.is_active AS course_is_active,
    t.term_name
"""


class SectionRepository(BaseRepository):

    # FR-10: Retrieve a section with its course and term
    def find_by_id(self, section_id):

        query = f"""
            SELECT {SECTION_COLUMNS}
            FROM Sections AS s
            INNER JOIN Courses AS c
                ON s.course_id = c.course_id
            INNER JOIN AcademicTerms AS t
                ON s.term_id = t.term_id
            WHERE s.section_id = %s
        """

        return self.fetch_one(query, (section_id,))

    # FR-10: Active sections of active courses offered in a term
    def find_active_by_term(self, term_id):

        query = f"""
            SELECT {SECTION_COLUMNS}
            FROM Sections AS s
            INNER JOIN Courses AS c
                ON s.course_id = c.course_id
            INNER JOIN AcademicTerms AS t
                ON s.term_id = t.term_id
            WHERE s.term_id = %s
                AND s.is_active = 1
                AND c.is_active = 1
            ORDER BY
                c.course_code ASC,
                s.section_number ASC
        """

        return self.fetch_all(query, (term_id,))

    # FR-12: Meeting times for a set of sections
    def get_meeting_times(self, section_ids):

        section_ids = [int(section_id) for section_id in section_ids]

        if not section_ids:
            return []

        placeholders = ", ".join(["%s"] * len(section_ids))

        query = f"""
            SELECT
                meeting_id,
                section_id,
                day_of_week,
                start_time,
                end_time,
                location
            FROM MeetingTimes
            WHERE section_id IN ({placeholders})
            ORDER BY
                section_id ASC,
                FIELD(
                    day_of_week,
                    'Sunday', 'Monday', 'Tuesday', 'Wednesday',
                    'Thursday', 'Friday', 'Saturday'
                ),
                start_time ASC
        """

        return self.fetch_all(query, tuple(section_ids))
