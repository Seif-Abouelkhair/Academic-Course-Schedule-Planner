"""FR-23: Academic record CSV export.

Builds a CSV file of the authenticated student's own completed-course
records. The student is always taken from the authenticated session by
the controller, never from the request, so a student cannot export
another student's records.
"""

import csv
import io
import re

from ..repositories.repository_factory import RepositoryFactory


CSV_HEADERS = (
    "Course Code",
    "Course Title",
    "Term",
    "Term Start Date",
    "Credit Hours",
    "Earned Credits",
    "Grade",
)

# OWASP CSV injection guidance: spreadsheet applications treat a cell
# that starts with one of these characters as a formula.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")

SAFE_FILENAME_PATTERN = re.compile(r"[^A-Za-z0-9_-]")


def neutralize_formula(value):
    """Return a text cell that spreadsheets will not evaluate.

    Numbers are left unchanged. Text that begins with a formula trigger
    (after leading spaces, which Excel ignores) is prefixed with a single
    quote so it is displayed literally.
    """

    if value is None:
        return ""

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value

    text = str(value)

    if text.lstrip(" ").startswith(FORMULA_PREFIXES):
        return "'" + text

    return text


class AcademicRecordExportService:

    def __init__(self, completed_course_repository=None):

        self.completed_course_repository = (
            completed_course_repository
            or RepositoryFactory.create_completed_course_repository()
        )

    @staticmethod
    def _sort_key(record):

        return (
            str(record.get("start_date") or ""),
            str(record.get("course_code") or ""),
            record.get("completed_course_id") or 0,
        )

    def get_rows(self, student_id):
        """Rows for the student's own records, oldest term first."""

        records = self.completed_course_repository.find_by_student_id(
            student_id
        )

        rows = []

        for record in sorted(records or [], key=self._sort_key):

            start_date = record.get("start_date")

            rows.append([
                neutralize_formula(record.get("course_code")),
                neutralize_formula(record.get("course_title")),
                neutralize_formula(record.get("term_name")),
                start_date.isoformat() if hasattr(start_date, "isoformat")
                else neutralize_formula(start_date),
                neutralize_formula(record.get("credit_hours")),
                neutralize_formula(record.get("earned_credits")),
                neutralize_formula(record.get("grade")),
            ])

        return rows

    def build_csv(self, student_id):
        """Return the CSV document as text (header row first)."""

        buffer = io.StringIO()

        writer = csv.writer(
            buffer,
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\r\n"
        )

        writer.writerow(CSV_HEADERS)
        writer.writerows(self.get_rows(student_id))

        return buffer.getvalue()

    @staticmethod
    def build_filename(student_number):

        safe_number = SAFE_FILENAME_PATTERN.sub(
            "", str(student_number or "")
        )

        if not safe_number:
            return "academic_record.csv"

        return f"academic_record_{safe_number}.csv"
