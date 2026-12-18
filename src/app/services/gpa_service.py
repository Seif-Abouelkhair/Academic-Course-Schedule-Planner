from decimal import Decimal, ROUND_HALF_UP

from ..repositories.repository_factory import RepositoryFactory


class GPAService:
    REPEAT_COURSE_POLICY = "Include all graded attempts"
    REPEAT_POLICIES = {
        "all_attempts": REPEAT_COURSE_POLICY,
        "latest_attempt": "Latest eligible graded attempt per course",
        "best_attempt": "Highest-point eligible graded attempt per course",
    }

    def __init__(self):
        self.completed_course_repository = RepositoryFactory.create_completed_course_repository()

    def get_grading_scale(self, lock=False):
        repo = self.completed_course_repository
        scales = repo.get_active_grade_scales(lock=True) if lock else repo.get_active_grade_scales()
        if not scales:
            return None, "No active grading scale is configured."
        if len(scales) > 1:
            return None, "Multiple active grading scales are configured."
        scale = scales[0]
        entries = (repo.get_grade_entries(scale["scale_id"], lock=True) if lock
                   else repo.get_grade_entries(scale["scale_id"]))
        if not entries:
            return None, "The active grading scale has no grade entries."
        policy = scale.get("repeat_policy", "all_attempts")
        if policy not in self.REPEAT_POLICIES:
            return None, "The active grading scale has an invalid repeat-course policy."
        points, include, earns = {}, {}, {}
        for entry in entries:
            grade = entry["letter_grade"].strip().upper()
            points[grade] = Decimal(str(entry["grade_points"]))
            include[grade] = bool(entry.get("include_in_gpa", True))
            earns[grade] = bool(entry.get("earns_credit", grade != "F"))
        return {
            "scale_id": scale["scale_id"], "scale_name": scale["scale_name"],
            "description": scale["description"], "grade_points": points,
            "include_in_gpa": include, "earns_credit": earns, "repeat_policy": policy,
            "grade_rules": [
                {"grade": grade, "points": points[grade], "include_in_gpa": include[grade],
                 "earns_credit": earns[grade]} for grade in points
            ],
        }, None

    @staticmethod
    def _grade(record):
        return str(record.get("grade") or "").strip().upper()

    @staticmethod
    def _chronology(record):
        # Actual academic term dates, then stable identifiers for ties.
        return (str(record.get("start_date") or ""), record.get("term_id", 0),
                record.get("completed_course_id", 0))

    def calculate_gpa(self, records, grade_points, include_in_gpa=None, repeat_policy="all_attempts"):
        if repeat_policy not in self.REPEAT_POLICIES:
            raise ValueError("Invalid repeat-course policy.")
        include_in_gpa = include_in_gpa or {}
        excluded, eligible = [], []

        def exclude(record, reason):
            excluded.append({
                "completed_course_id": record["completed_course_id"],
                "course_code": record["course_code"], "grade": self._grade(record),
                "term_name": record.get("term_name"), "reason": reason,
            })

        for record in records:
            grade = self._grade(record)
            credits = record["credit_hours"]
            if grade not in grade_points:
                exclude(record, "Missing or unsupported grade.")
            elif credits is None or credits <= 0:
                exclude(record, "Invalid credit hours.")
            elif not include_in_gpa.get(grade, True):
                exclude(record, "Excluded by the configured grade-inclusion policy.")
            else:
                eligible.append(record)

        if repeat_policy != "all_attempts":
            selected = {}
            def rank(record):
                chronology = self._chronology(record)
                if repeat_policy == "best_attempt":
                    return (Decimal(str(grade_points[self._grade(record)])), chronology)
                return chronology
            for record in eligible:
                key = record["course_id"]
                if key not in selected or rank(record) > rank(selected[key]):
                    selected[key] = record
            kept = list(selected.values())
            selected_ids = {record["completed_course_id"] for record in kept}
            for record in eligible:
                if record["completed_course_id"] not in selected_ids:
                    exclude(record, "Excluded by repeat policy: " + self.REPEAT_POLICIES[repeat_policy])
            eligible = kept

        total_credit_hours = sum(record["credit_hours"] for record in eligible)
        total_quality_points = sum(
            (Decimal(str(grade_points[self._grade(record)])) * record["credit_hours"]
             for record in eligible), Decimal("0.00")
        )
        gpa = None if total_credit_hours == 0 else (
            total_quality_points / Decimal(total_credit_hours)
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return {
            "gpa": gpa, "total_quality_points": total_quality_points,
            "total_credit_hours": total_credit_hours, "included_courses": len(eligible),
            "excluded_courses": excluded,
        }

    def _calculate(self, records, scale, cumulative=False):
        policy = scale["repeat_policy"] if cumulative else "all_attempts"
        result = self.calculate_gpa(records, scale["grade_points"], scale["include_in_gpa"], policy)
        result.update({
            "scale_name": scale["scale_name"], "scale_description": scale["description"],
            "grade_rules": scale["grade_rules"], "repeat_course_policy": self.REPEAT_POLICIES[policy],
            "error": None,
        })
        return result

    def calculate_semester_gpa(self, student_id, term_id):
        records = self.completed_course_repository.find_by_student_id(student_id)
        scale, error = self.get_grading_scale()
        if error:
            return {"gpa": None, "error": error}
        result = self._calculate([r for r in records if r["term_id"] == term_id], scale)
        result["term_id"] = term_id
        return result

    def calculate_cumulative_gpa(self, student_id):
        records = self.completed_course_repository.find_by_student_id(student_id)
        scale, error = self.get_grading_scale()
        if error:
            return {"gpa": None, "error": error}
        return self._calculate(records, scale, cumulative=True)

    def calculate_all_semester_gpas(self, student_id):
        records = self.completed_course_repository.find_by_student_id(student_id)
        scale, error = self.get_grading_scale()
        if error:
            return {"semesters": [], "error": error}
        groups = {}
        for record in records:
            groups.setdefault(record["term_id"], []).append(record)
        semesters = []
        for term_id, term_records in groups.items():
            result = self._calculate(term_records, scale)
            result.update({"term_id": term_id, "term_name": term_records[0]["term_name"]})
            semesters.append(result)
        return {"semesters": semesters, "error": None}
