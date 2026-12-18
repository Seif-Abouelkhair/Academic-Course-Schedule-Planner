import re

from ..repositories.admin_report_repository import AdminReportRepository
from ..repositories.repository_factory import RepositoryFactory


class AdminReportService:
    REPORT_TYPES = {
        "offerings": "Course and section capacity",
        "demand": "Student planning demand",
    }

    def __init__(self, section_repository=None, report_repository=None):
        self.sections = section_repository or RepositoryFactory.create_section_repository()
        self.reports = report_repository or AdminReportRepository()

    @staticmethod
    def summarize_offerings(sections):
        """Aggregate capacities by course/term without treating unknown seats as zero."""
        groups = {}
        for section in sections:
            key = (section["term_id"], section["course_id"])
            summary = groups.setdefault(key, {
                "term_name": section["term_name"],
                "course_code": section["course_code"],
                "course_title": section["course_title"],
                "course_is_active": section["course_is_active"],
                "section_count": 0,
                "active_section_count": 0,
                "capacity": 0,
                "known_available_seats": None,
                "unknown_seat_sections": 0,
            })
            summary["section_count"] += 1
            summary["active_section_count"] += bool(
                section["is_active"] and section["course_is_active"]
            )
            summary["capacity"] += section["capacity"]
            seats = section["available_seats"]
            if seats is None:
                summary["unknown_seat_sections"] += 1
            else:
                summary["known_available_seats"] = (
                    (summary["known_available_seats"] or 0) + seats
                )
        return list(groups.values())

    def generate(self, report_type="offerings", term=""):
        terms = self.sections.term_options()
        report = {
            "report_types": self.REPORT_TYPES,
            "selected_report": report_type,
            "selected_term": term,
            "terms": terms,
            "course_rows": [],
            "section_rows": [],
            "error": None,
        }
        if report_type not in self.REPORT_TYPES:
            report["error"] = "Select a valid report type."
            return report

        term_id = None
        if term != "":
            if not re.fullmatch(r"[0-9]{1,10}", str(term)):
                report["error"] = "Select a valid academic term."
                return report
            term_id = int(term)
            if term_id not in {row["term_id"] for row in terms}:
                report["error"] = "Select a valid academic term."
                return report
            report["selected_term"] = str(term_id)

        if report_type == "offerings":
            report["section_rows"] = self.sections.list_admin_sections(term_id)
            report["course_rows"] = self.summarize_offerings(report["section_rows"])
        else:
            report["course_rows"] = self.reports.course_demand(term_id)
            report["section_rows"] = self.reports.section_demand(term_id)
        return report
