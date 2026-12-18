from ..repositories.repository_factory import RepositoryFactory
from .prerequisite_service import PrerequisiteService


class PrerequisiteSummaryService:
    """Summarize eligibility for active, not-yet-passed program-linked courses."""

    def __init__(self, requirement_repository=None, prerequisite_service=None):
        self.requirement_repository = (
            requirement_repository or RepositoryFactory.create_degree_requirement_repository()
        )
        self.prerequisite_service = prerequisite_service or PrerequisiteService()

    def summarize(self, student_id, program_id, records):
        if program_id is None:
            return {"courses": [], "warning": "Academic program information is unavailable."}
        linked = self.requirement_repository.find_courses_by_program_id(program_id)
        if not linked:
            return {"courses": [], "warning": "No courses are mapped to your program requirements."}

        passed = {
            record["course_id"] for record in records
            if record.get("grade")
            and record.get("configured_earns_credit", str(record["grade"]).strip().upper() != "F")
            and record.get("earned_credits") is not None
            and 0 < record["earned_credits"] <= record["credit_hours"]
        }
        remaining = {
            row["course_id"]: row for row in linked
            if row["is_active"] and row["course_id"] not in passed
        }
        courses = []
        for course_id, course in sorted(remaining.items(), key=lambda item: item[1]["course_code"]):
            result = self.prerequisite_service.check_eligibility(student_id, course_id)
            if result["unsatisfied"] or result["unverified"]:
                courses.append({
                    "course_id": course_id, "course_code": course["course_code"],
                    "course_title": course["course_title"], "status": result["status"],
                    "unsatisfied": result["unsatisfied"], "unverified": result["unverified"],
                })
        return {"courses": courses, "warning": None}
