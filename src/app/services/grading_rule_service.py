import re
from decimal import Decimal

from mysql.connector import Error

from ..repositories.audit_repository import AuditRepository
from ..repositories.grading_rule_repository import GradingRuleRepository
from .academic_rule_errors import AcademicRuleError, AcademicRuleNotFound


class GradingRuleService:
    POLICIES = {
        "all_attempts": "Include all graded attempts",
        "latest_attempt": "Latest eligible graded attempt per course",
        "best_attempt": "Highest-point eligible graded attempt per course",
    }

    def __init__(self, repository=None, audit=None):
        self.repository = repository or GradingRuleRepository()
        self.audit = audit or AuditRepository()

    def get(self, scale_id):
        scale = next((row for row in self.repository.scales()
                      if row["scale_id"] == scale_id), None)
        if scale is None:
            raise AcademicRuleNotFound("Grading scale not found.")
        return scale, self.repository.entries(scale_id)

    @staticmethod
    def decimal(value, label, maximum):
        value = str(value if value is not None else "").strip()
        if not re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", value):
            raise AcademicRuleError(f"{label} must have at most two decimal places.")
        number = Decimal(value)
        if number > maximum:
            raise AcademicRuleError(f"{label} must be between 0 and {maximum}.")
        return number

    @staticmethod
    def flag(value):
        if value in (True, 1, "1"):
            return True
        if value in (False, 0, "0"):
            return False
        raise AcademicRuleError("Invalid GPA or earned-credit setting.")

    @classmethod
    def validate(cls, form, rows):
        name = str(form.get("scale_name") or "").strip()
        desc = str(form.get("description") or "").strip()
        policy = form.get("repeat_policy")
        if not name or len(name) > 100:
            raise AcademicRuleError("Scale name is required (maximum 100 characters).")
        if len(desc.encode("utf-8")) > 65535:
            raise AcademicRuleError("Description exceeds the permitted length.")
        if policy not in cls.POLICIES:
            raise AcademicRuleError("Invalid repeat-course policy.")
        entries, grades = [], set()
        for row in rows:
            grade = str(row.get("letter_grade") or "").strip().upper()
            if not grade or len(grade) > 10:
                raise AcademicRuleError("Each grade needs a unique letter or code (maximum 10 characters).")
            if grade in grades:
                raise AcademicRuleError("Duplicate grade definitions are not allowed.")
            grades.add(grade)
            points = cls.decimal(row.get("grade_points"), "Grade points", Decimal("99.99"))
            minimum = cls.decimal(row.get("min_percentage"), "Minimum percentage", Decimal("100"))
            maximum = cls.decimal(row.get("max_percentage"), "Maximum percentage", Decimal("100"))
            if minimum > maximum:
                raise AcademicRuleError("Minimum percentage cannot exceed maximum percentage.")
            flags = [cls.flag(row.get(key)) for key in ("include_in_gpa", "earns_credit")]
            entries.append({"letter_grade": grade, "grade_points": points,
                            "min_percentage": minimum, "max_percentage": maximum,
                            "include_in_gpa": flags[0], "earns_credit": flags[1]})
        if not entries or not any(row["include_in_gpa"] for row in entries):
            raise AcademicRuleError("Provide at least one grade included in GPA.")
        bands = sorted(entries, key=lambda row: row["min_percentage"])
        for previous, current in zip(bands, bands[1:]):
            if current["min_percentage"] <= previous["max_percentage"]:
                raise AcademicRuleError("Grade percentage ranges cannot overlap.")
        return name, desc or None, policy, entries

    def protect_referenced_grades(self, entries, old_entries):
        recorded, prerequisite = self.repository.referenced_grades()
        new = {row["letter_grade"].strip().upper(): row for row in entries}
        old = {row["letter_grade"].strip().upper(): row for row in old_entries}
        missing = (recorded | prerequisite) - set(new)
        if missing:
            raise AcademicRuleError("Grades referenced by academic records or prerequisites cannot be removed: "
                                    + ", ".join(sorted(missing)))
        changed = {grade for grade in recorded if grade in old
                   and self.flag(old[grade]["earns_credit"]) != self.flag(new[grade]["earns_credit"])}
        if changed:
            raise AcademicRuleError("Earned-credit rules cannot change for existing recorded grades: "
                                    + ", ".join(sorted(changed)))

    def save(self, admin_id, form, rows, scale_id=None):
        name, desc, policy, entries = self.validate(form, rows)
        try:
            with self.repository.transaction():
                scales = self.repository.scales(lock=True)
                existing = next((row for row in scales if row["scale_id"] == scale_id), None)
                if scale_id is not None and existing is None:
                    raise AcademicRuleNotFound("Grading scale not found.")
                before = None
                if existing:
                    old_entries = self.repository.entries(scale_id, lock=True)
                    before = {"scale": existing, "entries": old_entries}
                    if existing["is_active"]:
                        self.protect_referenced_grades(entries, old_entries)
                new_id = self.repository.save_scale(scale_id, name, desc, policy, entries)
                after = {"scale_name": name, "description": desc, "repeat_policy": policy,
                         "is_active": bool(existing and existing["is_active"]), "entries": entries}
                self.audit.record(admin_id, "grade_scale", new_id,
                                  "create" if scale_id is None else "update", before, after)
                return new_id
        except Error as exc:
            if exc.errno == 1062:
                raise AcademicRuleError("A scale with that name already exists.") from exc
            raise

    def activate(self, admin_id, scale_id, confirmed):
        if confirmed != "yes":
            raise AcademicRuleError("Confirm grading-scale activation first.")
        with self.repository.transaction():
            scales = self.repository.scales(lock=True)
            target = next((row for row in scales if row["scale_id"] == scale_id), None)
            if target is None:
                raise AcademicRuleNotFound("Grading scale not found.")
            entries = self.repository.entries(scale_id, lock=True)
            # Revalidate scale data before it becomes the student-facing policy.
            self.validate(target, entries)
            active = [row for row in scales if row["is_active"]]
            previous_entries = self.repository.entries(active[0]["scale_id"], lock=True) if len(active) == 1 else []
            self.protect_referenced_grades(entries, previous_entries)
            self.repository.activate(scale_id)
            self.audit.record(admin_id, "grade_scale", scale_id, "activate",
                              {"active_scales": active}, {"active_scale": target["scale_name"]})
