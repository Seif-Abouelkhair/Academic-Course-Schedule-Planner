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


    def list_admin_sections(self, term_id=None):
        query = f"""
            SELECT {SECTION_COLUMNS}, s.delivery_mode
            FROM Sections s JOIN Courses c ON c.course_id = s.course_id
            JOIN AcademicTerms t ON t.term_id = s.term_id
        """
        params = ()
        if term_id is not None:
            query += " WHERE s.term_id = %s"
            params = (term_id,)
        query += " ORDER BY t.start_date DESC, c.course_code, s.section_number"
        return self.fetch_all(query, params)

    def get_admin_section(self, section_id):
        return self.fetch_one("SELECT * FROM Sections WHERE section_id = %s", (section_id,))

    def lock_section(self, section_id):
        return self.fetch_one("SELECT * FROM Sections WHERE section_id = %s FOR UPDATE",
                              (section_id,))

    def lock_course_and_term(self, course_id, term_id):
        course = self.fetch_one("SELECT course_id FROM Courses WHERE course_id = %s FOR SHARE",
                                (course_id,))
        term = self.fetch_one("SELECT term_id FROM AcademicTerms WHERE term_id = %s FOR SHARE",
                              (term_id,))
        return course is not None and term is not None

    def has_planned_reference(self, section_id):
        return self.fetch_one(
            "SELECT plan_id FROM PlannedSections WHERE section_id = %s LIMIT 1 FOR UPDATE",
            (section_id,),
        ) is not None

    def course_options(self):
        return self.fetch_all("SELECT course_id, course_code, course_title, is_active "
                              "FROM Courses ORDER BY course_code")

    def term_options(self):
        return self.fetch_all("SELECT term_id, term_name FROM AcademicTerms ORDER BY start_date DESC")

    def _write(self, sql, params):
        cursor = self.db.cursor()
        try:
            cursor.execute(sql, params)
            return cursor.lastrowid
        finally:
            cursor.close()

    def create_section(self, section):
        return self._write(
            """INSERT INTO Sections (course_id, term_id, section_number, instructor,
               capacity, available_seats, is_active, delivery_mode)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            section.values(),
        )

    def update_section(self, section_id, section):
        self._write(
            """UPDATE Sections SET course_id=%s, term_id=%s, section_number=%s,
               instructor=%s, capacity=%s, available_seats=%s, is_active=%s,
               delivery_mode=%s WHERE section_id=%s""",
            (*section.values(), section_id),
        )

    def replace_meetings(self, section_id, meetings):
        cursor = self.db.cursor()
        try:
            cursor.execute("DELETE FROM MeetingTimes WHERE section_id = %s", (section_id,))
            if meetings:
                cursor.executemany(
                    """INSERT INTO MeetingTimes
                       (section_id, day_of_week, start_time, end_time, location)
                       VALUES (%s, %s, %s, %s, %s)""",
                    [(section_id, m.day_of_week, m.start_label, m.end_label, m.location)
                     for m in meetings],
                )
        finally:
            cursor.close()
