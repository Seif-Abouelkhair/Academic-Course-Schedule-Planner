from .base_repository import BaseRepository
from ..models.semester_plan import SemesterPlan


# FR-15: One readable line describing a section's meeting times.
# The same expression is stored and compared, so both always match.
MEETING_SUMMARY = """
    (
        SELECT COALESCE(
            GROUP_CONCAT(
                CONCAT(
                    m.day_of_week, ' ',
                    TIME_FORMAT(m.start_time, '%H:%i'), '-',
                    TIME_FORMAT(m.end_time, '%H:%i'),
                    IF(
                        COALESCE(m.location, '') = '',
                        '',
                        CONCAT(' (', m.location, ')')
                    )
                )
                ORDER BY
                    m.day_of_week + 0,
                    m.start_time,
                    m.end_time,
                    m.location
                SEPARATOR '; '
            ),
            ''
        )
        FROM MeetingTimes AS m
        WHERE m.section_id = s.section_id
    )
"""


class SemesterPlanRepository(BaseRepository):

    # ------------------------------------------------------------------
    # Academic terms
    # ------------------------------------------------------------------

    # FR-09: Terms that have not ended yet are available for planning
    def get_available_terms(self, today):

        query = """
            SELECT
                term_id,
                term_name,
                start_date,
                end_date
            FROM AcademicTerms
            WHERE end_date >= %s
            ORDER BY start_date ASC
        """

        return self.fetch_all(query, (today,))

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

    # ------------------------------------------------------------------
    # Semester plans (every query is restricted to the owner)
    # ------------------------------------------------------------------

    # FR-09: All plans belonging to a student with credit totals
    def find_by_student_id(self, student_id):

        query = """
            SELECT
                sp.plan_id,
                sp.student_id,
                sp.term_id,
                sp.plan_name,
                sp.is_preferred,
                sp.created_at,
                sp.updated_at,
                t.term_name,
                t.start_date,
                COUNT(ps.section_id) AS section_count,
                COALESCE(SUM(c.credit_hours), 0) AS total_credit_hours
            FROM SemesterPlans AS sp
            INNER JOIN AcademicTerms AS t
                ON sp.term_id = t.term_id
            LEFT JOIN PlannedSections AS ps
                ON ps.plan_id = sp.plan_id
            LEFT JOIN Sections AS s
                ON ps.section_id = s.section_id
            LEFT JOIN Courses AS c
                ON s.course_id = c.course_id
            WHERE sp.student_id = %s
            GROUP BY
                sp.plan_id,
                sp.student_id,
                sp.term_id,
                sp.plan_name,
                sp.is_preferred,
                sp.created_at,
                sp.updated_at,
                t.term_name,
                t.start_date
            ORDER BY
                t.start_date DESC,
                sp.is_preferred DESC,
                sp.plan_name ASC
        """

        return self.fetch_all(query, (student_id,))

    # FR-09: Retrieve one plan only if it belongs to the student
    def find_by_id(self, plan_id, student_id):

        query = """
            SELECT
                sp.plan_id,
                sp.student_id,
                sp.term_id,
                sp.plan_name,
                sp.is_preferred,
                sp.created_at,
                sp.updated_at,
                t.term_name
            FROM SemesterPlans AS sp
            INNER JOIN AcademicTerms AS t
                ON sp.term_id = t.term_id
            WHERE sp.plan_id = %s
                AND sp.student_id = %s
        """

        return self.fetch_one(query, (plan_id, student_id))

    # FR-09: Duplicate plan name check (case-insensitive collation)
    def plan_name_exists(self, student_id, term_id, plan_name):

        query = """
            SELECT plan_id
            FROM SemesterPlans
            WHERE student_id = %s
                AND term_id = %s
                AND plan_name = %s
        """

        return self.fetch_one(
            query,
            (student_id, term_id, plan_name)
        ) is not None

    # FR-09: Create a plan; a preferred plan replaces the old preference
    def create(self, plan: SemesterPlan):

        db = self.db
        cursor = db.cursor()

        try:

            if plan.is_preferred:

                cursor.execute(
                    """
                    UPDATE SemesterPlans
                    SET is_preferred = FALSE
                    WHERE student_id = %s
                        AND term_id = %s
                    """,
                    (plan.student_id, plan.term_id)
                )

            cursor.execute(
                """
                INSERT INTO SemesterPlans (
                    student_id,
                    term_id,
                    plan_name,
                    is_preferred
                )
                VALUES (%s, %s, %s, %s)
                """,
                (
                    plan.student_id,
                    plan.term_id,
                    plan.plan_name,
                    bool(plan.is_preferred)
                )
            )

            plan_id = cursor.lastrowid

            db.commit()

            return plan_id

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # FR-09: Mark one plan as preferred for its term
    def set_preferred(self, plan_id, student_id, term_id):

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(
                """
                UPDATE SemesterPlans
                SET is_preferred = CASE
                    WHEN plan_id = %s THEN TRUE
                    ELSE FALSE
                END
                WHERE student_id = %s
                    AND term_id = %s
                """,
                (plan_id, student_id, term_id)
            )

            affected_rows = cursor.rowcount

            db.commit()

            return affected_rows

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # ------------------------------------------------------------------
    # Planned sections
    # ------------------------------------------------------------------

    # FR-10/FR-11: Sections selected in a plan owned by the student
    def get_planned_sections(self, plan_id, student_id):

        query = f"""
            SELECT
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
                ps.added_at,
                ps.reviewed_at,
                ps.reviewed_capacity,
                ps.reviewed_available_seats,
                ps.reviewed_meetings,
                {MEETING_SUMMARY} AS current_meetings
            FROM PlannedSections AS ps
            INNER JOIN SemesterPlans AS sp
                ON ps.plan_id = sp.plan_id
            INNER JOIN Sections AS s
                ON ps.section_id = s.section_id
            INNER JOIN Courses AS c
                ON s.course_id = c.course_id
            WHERE ps.plan_id = %s
                AND sp.student_id = %s
            ORDER BY
                c.course_code ASC,
                s.section_number ASC
        """

        return self.fetch_all(query, (plan_id, student_id))

    @staticmethod
    def _touch_plan(cursor, plan_id, student_id):

        cursor.execute(
            """
            UPDATE SemesterPlans
            SET updated_at = CURRENT_TIMESTAMP
            WHERE plan_id = %s
                AND student_id = %s
            """,
            (plan_id, student_id)
        )

    # FR-15: Remember the section details the student is saving
    @staticmethod
    def _record_review_baseline(
        cursor,
        plan_id,
        student_id,
        section_id=None
    ):

        query = f"""
            UPDATE PlannedSections AS ps
            INNER JOIN SemesterPlans AS sp
                ON ps.plan_id = sp.plan_id
            INNER JOIN Sections AS s
                ON ps.section_id = s.section_id
            SET
                ps.reviewed_at = CURRENT_TIMESTAMP,
                ps.reviewed_capacity = s.capacity,
                ps.reviewed_available_seats = s.available_seats,
                ps.reviewed_meetings = {MEETING_SUMMARY}
            WHERE ps.plan_id = %s
                AND sp.student_id = %s
        """

        params = [plan_id, student_id]

        if section_id is not None:
            query += " AND ps.section_id = %s"
            params.append(section_id)

        cursor.execute(query, tuple(params))

    # FR-15: Save the plan and accept its current section details
    def save_plan(self, plan_id, student_id):

        db = self.db
        cursor = db.cursor()

        try:

            self._record_review_baseline(cursor, plan_id, student_id)
            self._touch_plan(cursor, plan_id, student_id)

            db.commit()

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # FR-10: Insert only when the plan belongs to the student
    def add_section(self, plan_id, student_id, section_id):

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(
                """
                INSERT INTO PlannedSections (plan_id, section_id)
                SELECT sp.plan_id, %s
                FROM SemesterPlans AS sp
                WHERE sp.plan_id = %s
                    AND sp.student_id = %s
                """,
                (section_id, plan_id, student_id)
            )

            affected_rows = cursor.rowcount

            if affected_rows:
                self._touch_plan(cursor, plan_id, student_id)
                self._record_review_baseline(
                    cursor,
                    plan_id,
                    student_id,
                    section_id
                )

            db.commit()

            return affected_rows

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # FR-11: Remove a section from a plan owned by the student
    def remove_section(self, plan_id, student_id, section_id):

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(
                """
                DELETE ps
                FROM PlannedSections AS ps
                INNER JOIN SemesterPlans AS sp
                    ON ps.plan_id = sp.plan_id
                WHERE ps.plan_id = %s
                    AND ps.section_id = %s
                    AND sp.student_id = %s
                """,
                (plan_id, section_id, student_id)
            )

            affected_rows = cursor.rowcount

            if affected_rows:
                self._touch_plan(cursor, plan_id, student_id)

            db.commit()

            return affected_rows

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # FR-27: Copy a validated plan into a new draft in one transaction.
    # The source plan is locked and re-read so that the sections copied
    # are exactly the sections the service validated. The source plan
    # itself is never modified. Returns the new plan_id, or None when the
    # source plan no longer exists for this student or has changed.
    def duplicate_plan(
        self,
        source_plan_id,
        student_id,
        new_plan_name,
        expected_section_ids
    ):

        db = self.db
        cursor = db.cursor()

        expected = sorted({int(section_id) for section_id in expected_section_ids})

        try:

            # Lock the owned source plan for the duration of the copy.
            cursor.execute(
                """
                SELECT plan_id, term_id
                FROM SemesterPlans
                WHERE plan_id = %s
                    AND student_id = %s
                FOR UPDATE
                """,
                (source_plan_id, student_id)
            )

            source = cursor.fetchone()

            if source is None:
                db.rollback()
                return None

            term_id = source[1]

            cursor.execute(
                """
                SELECT ps.section_id
                FROM PlannedSections AS ps
                WHERE ps.plan_id = %s
                ORDER BY ps.section_id
                FOR UPDATE
                """,
                (source_plan_id,)
            )

            current = sorted(row[0] for row in cursor.fetchall())

            if current != expected:
                db.rollback()
                return None

            cursor.execute(
                """
                INSERT INTO SemesterPlans (
                    student_id,
                    term_id,
                    plan_name,
                    is_preferred
                )
                VALUES (%s, %s, %s, FALSE)
                """,
                (student_id, term_id, new_plan_name)
            )

            new_plan_id = cursor.lastrowid

            if expected:
                cursor.executemany(
                    """
                    INSERT INTO PlannedSections (plan_id, section_id)
                    VALUES (%s, %s)
                    """,
                    [(new_plan_id, section_id) for section_id in expected]
                )

                # FR-15: The new draft starts from the current section details.
                self._record_review_baseline(cursor, new_plan_id, student_id)

            db.commit()

            return new_plan_id

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()

    # FR-11: Atomic replacement; the original section is kept on failure
    def replace_section(
        self,
        plan_id,
        student_id,
        old_section_id,
        new_section_id
    ):

        db = self.db
        cursor = db.cursor()

        try:

            cursor.execute(
                """
                DELETE ps
                FROM PlannedSections AS ps
                INNER JOIN SemesterPlans AS sp
                    ON ps.plan_id = sp.plan_id
                WHERE ps.plan_id = %s
                    AND ps.section_id = %s
                    AND sp.student_id = %s
                """,
                (plan_id, old_section_id, student_id)
            )

            if cursor.rowcount != 1:
                db.rollback()
                return False

            cursor.execute(
                """
                INSERT INTO PlannedSections (plan_id, section_id)
                SELECT sp.plan_id, %s
                FROM SemesterPlans AS sp
                WHERE sp.plan_id = %s
                    AND sp.student_id = %s
                """,
                (new_section_id, plan_id, student_id)
            )

            if cursor.rowcount != 1:
                db.rollback()
                return False

            self._touch_plan(cursor, plan_id, student_id)
            self._record_review_baseline(
                cursor,
                plan_id,
                student_id,
                new_section_id
            )

            db.commit()

            return True

        except Exception:

            db.rollback()
            raise

        finally:

            cursor.close()
