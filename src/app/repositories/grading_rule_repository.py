from .base_repository import BaseRepository


class GradingRuleRepository(BaseRepository):
    def scales(self, lock=False):
        sql = "SELECT * FROM GradeScales ORDER BY scale_id"
        if lock:
            sql += " FOR UPDATE"
        return self.fetch_all(sql)

    def active_scale(self):
        rows = self.fetch_all("SELECT * FROM GradeScales WHERE is_active=TRUE")
        return rows[0] if len(rows) == 1 else None

    def entries(self, scale_id, lock=False):
        sql = "SELECT * FROM GradeScaleEntries WHERE scale_id=%s ORDER BY max_percentage DESC"
        if lock:
            sql += " FOR UPDATE"
        return self.fetch_all(sql, (scale_id,))

    def referenced_grades(self):
        records = self.fetch_all("SELECT grade FROM CompletedCourses FOR UPDATE")
        prerequisites = self.fetch_all(
            "SELECT minimum_grade FROM Prerequisites WHERE minimum_grade IS NOT NULL FOR UPDATE"
        )
        return (
            {row["grade"].strip().upper() for row in records if row["grade"]},
            {row["minimum_grade"].strip().upper() for row in prerequisites if row["minimum_grade"]},
        )

    def save_scale(self, scale_id, name, description, repeat_policy, entries):
        cursor = self.db.cursor()
        try:
            if scale_id is None:
                cursor.execute(
                    """INSERT INTO GradeScales (scale_name,description,repeat_policy,is_active)
                       VALUES (%s,%s,%s,FALSE)""", (name, description, repeat_policy)
                )
                scale_id = cursor.lastrowid
            else:
                cursor.execute(
                    "UPDATE GradeScales SET scale_name=%s,description=%s,repeat_policy=%s WHERE scale_id=%s",
                    (name, description, repeat_policy, scale_id),
                )
            # No foreign keys reference individual entries. The complete scale
            # is validated before this atomic replacement.
            cursor.execute("DELETE FROM GradeScaleEntries WHERE scale_id=%s", (scale_id,))
            cursor.executemany(
                """INSERT INTO GradeScaleEntries (scale_id,letter_grade,grade_points,
                   min_percentage,max_percentage,include_in_gpa,earns_credit)
                   VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                [(scale_id, row["letter_grade"], row["grade_points"], row["min_percentage"],
                  row["max_percentage"], row["include_in_gpa"], row["earns_credit"])
                 for row in entries],
            )
            return scale_id
        finally:
            cursor.close()

    def activate(self, scale_id):
        cursor = self.db.cursor()
        try:
            cursor.execute("UPDATE GradeScales SET is_active=(scale_id=%s)", (scale_id,))
        finally:
            cursor.close()
