from mysql.connector import Error

from ..repositories.audit_repository import AuditRepository
from ..repositories.grading_rule_repository import GradingRuleRepository
from ..repositories.prerequisite_repository import PrerequisiteRepository
from .academic_rule_errors import AcademicRuleError, AcademicRuleNotFound


class AdminPrerequisiteService:
    def __init__(self, repository=None, grading=None, audit=None):
        self.repository = repository or PrerequisiteRepository()
        self.grading = grading or GradingRuleRepository()
        self.audit = audit or AuditRepository()

    def options(self):
        scale = self.grading.active_scale()
        grades = self.grading.entries(scale["scale_id"]) if scale else []
        return {"courses": self.repository.courses(), "grades": grades}

    @staticmethod
    def course_id(value):
        try:
            text = str(value)
            if not text.isascii() or not text.isdecimal() or len(text) > 10:
                raise ValueError
            result = int(text)
            if not 1 <= result <= 2147483647:
                raise ValueError
            return result
        except (ValueError, TypeError):
            raise AcademicRuleError("Select valid courses.")

    @staticmethod
    def has_cycle(rows, course_id, prerequisite_id):
        # Search from the proposed prerequisite back to the course.
        # Ignore the old version of the edge when updating a relationship.
        graph = {}
        for row in rows:
            pair = (row["course_id"], row["prerequisite_course_id"])
            if row["is_active"] and pair != (course_id, prerequisite_id):
                graph.setdefault(pair[0], set()).add(pair[1])
        pending, visited = [prerequisite_id], set()
        while pending:
            node = pending.pop()
            if node == course_id:
                return True
            if node not in visited:
                visited.add(node)
                pending.extend(graph.get(node, ()))
        return False

    def save(self, admin_id, course_id, prerequisite_id, minimum_grade, active, create):
        course_id, prerequisite_id = self.course_id(course_id), self.course_id(prerequisite_id)
        if course_id == prerequisite_id:
            raise AcademicRuleError("A course cannot be its own prerequisite.")
        if active not in ("0", "1"):
            raise AcademicRuleError("Invalid prerequisite status.")
        active = active == "1"
        minimum_grade = str(minimum_grade or "").strip().upper() or None
        try:
            with self.repository.transaction():
                # Serialize prerequisite mutations and grading changes. Lock courses
                # before the graph so concurrent edits cannot introduce cycles.
                scales = self.grading.scales(lock=True)
                courses = {row["course_id"] for row in self.repository.courses(lock=True)}
                if course_id not in courses or prerequisite_id not in courses:
                    raise AcademicRuleError("A selected course does not exist.")
                rows = self.repository.relationships(lock=True)
                before = next((row for row in rows if
                    (row["course_id"], row["prerequisite_course_id"]) == (course_id, prerequisite_id)), None)
                if before is not None and create:
                    raise AcademicRuleError("This prerequisite relationship already exists.")
                if before is None and not create:
                    raise AcademicRuleNotFound("Prerequisite relationship not found.")
                if active and minimum_grade:
                    active_scales = [row for row in scales if row["is_active"]]
                    scale = active_scales[0] if len(active_scales) == 1 else None
                    grades = {row["letter_grade"].strip().upper() for row in
                              self.grading.entries(scale["scale_id"], lock=True)} if scale else set()
                    if minimum_grade not in grades:
                        raise AcademicRuleError("Minimum grade is not in the active grading scale.")
                elif not active and minimum_grade and (
                    before is None or before["minimum_grade"] != minimum_grade
                ):
                    raise AcademicRuleError("Deactivate existing relationships without changing the minimum grade.")
                if active and self.has_cycle(rows, course_id, prerequisite_id):
                    raise AcademicRuleError("Circular prerequisite relationship is not allowed.")
                after = {"course_id": course_id, "prerequisite_course_id": prerequisite_id,
                         "minimum_grade": minimum_grade, "is_active": active}
                self.repository.save(course_id, prerequisite_id, minimum_grade, active, create)
                operation = "create" if create else (
                    "activate" if active and not before["is_active"] else
                    "deactivate" if not active and before["is_active"] else "update"
                )
                self.audit.record(admin_id, "prerequisite", f"{course_id}:{prerequisite_id}",
                                  operation, before, after)
        except Error as exc:
            if exc.errno == 1062:
                raise AcademicRuleError("This prerequisite relationship already exists.") from exc
            raise
