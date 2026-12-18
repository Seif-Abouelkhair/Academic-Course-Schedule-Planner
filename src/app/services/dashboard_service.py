from .academic_record_service import AcademicRecordService
from .graduation_service import GraduationService
from .semester_plan_service import SemesterPlanService


class DashboardService:
    """FR-21: Prepares the figures shown on the student dashboard.

    Every value comes from an existing service, so the dashboard always
    matches the Completed Courses, Graduation and Semester Plan pages.
    """

    def __init__(
        self,
        record_service=None,
        graduation_service=None,
        plan_service=None
    ):

        self.record_service = record_service or AcademicRecordService()

        self.graduation_service = (
            graduation_service or GraduationService()
        )

        self.plan_service = plan_service or SemesterPlanService()

    # FR-21: Semester GPA in chronological order
    def build_gpa_trend(self, summary):

        semester_gpas = summary["semester_gpas"]

        if semester_gpas["error"]:
            return {"error": semester_gpas["error"], "semesters": []}

        start_dates = {}
        passed_courses = {}

        for record in summary["records"]:

            term_id = record["term_id"]

            start_dates[term_id] = record["start_date"]

            passed_courses.setdefault(term_id, 0)

            if record["earned_credits"] > 0 and record.get("configured_earns_credit", True):
                passed_courses[term_id] += 1

        scale, error = self.record_service.gpa_service.get_grading_scale()

        if error:
            return {"error": error, "semesters": []}

        maximum = max((points for grade, points in scale["grade_points"].items()
                       if scale.get("include_in_gpa", {}).get(grade, True)), default=0)

        def percentage(gpa):

            if gpa is None or maximum <= 0:
                return None

            return round(float(gpa / maximum * 100), 2)

        semesters = [
            {
                "term_name": semester["term_name"],
                "gpa": semester["gpa"],
                "bar_percentage": percentage(semester["gpa"]),
                "credit_hours": semester["total_credit_hours"],
                "passed_courses": passed_courses[semester["term_id"]],
                "excluded_courses": len(semester["excluded_courses"])
            }
            for semester in sorted(
                semester_gpas["semesters"],
                key=lambda item: start_dates[item["term_id"]]
            )
        ]

        return {
            "error": None,
            "semesters": semesters,
            "maximum": maximum,
            "cumulative_percentage": percentage(
                summary["cumulative_gpa"]["gpa"]
            )
        }

    # FR-21: The preferred plan for the current or next term
    def get_current_plan(self, student_id):

        term_order = {
            term["term_id"]: position
            for position, term in enumerate(
                self.plan_service.get_available_terms()
            )
        }

        plans = [
            plan for plan in self.plan_service.get_plans(student_id)
            if plan["term_id"] in term_order
        ]

        if not plans:
            return None

        # Nearest term first; within it, the preferred plan first.
        # min() keeps the earlier plan when two are equal.
        plan = min(
            plans,
            key=lambda item: (
                term_order[item["term_id"]],
                not item["is_preferred"]
            )
        )

        details = self.plan_service.get_plan_details(
            student_id,
            plan["plan_id"]
        )

        if details is None:
            return None

        return {
            "plan": details["plan"],
            "section_count": len(details["sections"]),
            "total_credit_hours": details["total_credit_hours"],
            "status": details["analysis"]["status"],
            "conflict_count": len(details["analysis"]["conflicts"]),
            "review_count": len(details["review"]["flagged"])
        }

    # FR-21: Complete dashboard for one student
    def get_dashboard(self, student_id):

        summary = self.record_service.get_academic_summary(student_id)

        gpa_trend = self.build_gpa_trend(summary)

        return {
            "progress": summary["progress"],
            "cumulative_gpa": summary["cumulative_gpa"],
            "gpa_trend": gpa_trend,
            "latest_semester": (
                gpa_trend["semesters"][-1]
                if gpa_trend["semesters"]
                else None
            ),
            "graduation": (
                self.graduation_service
                .get_graduation_progress(student_id)
            ),
            "current_plan": self.get_current_plan(student_id)
        }
