"""FR-23: Unit tests for AcademicRecordExportService (no database)."""

import csv
import io
from datetime import date

import pytest

from src.app.services.academic_record_export_service import (
    CSV_HEADERS,
    AcademicRecordExportService,
    neutralize_formula
)


def record(record_id, code, title, term, start, grade, credits=3, earned=3):

    return {
        "completed_course_id": record_id,
        "student_id": 7,
        "course_id": record_id,
        "term_id": record_id,
        "course_code": code,
        "course_title": title,
        "term_name": term,
        "start_date": start,
        "credit_hours": credits,
        "earned_credits": earned,
        "grade": grade,
    }


class FakeCompletedCourseRepository:

    def __init__(self, records):
        self.records = records
        self.requested_student_ids = []

    def find_by_student_id(self, student_id):
        self.requested_student_ids.append(student_id)
        return list(self.records)


def parse(csv_text):

    return list(csv.reader(io.StringIO(csv_text)))


@pytest.mark.parametrize("value", [
    "=SUM(A1:A2)",
    "+1+1",
    "-2+3",
    "@HYPERLINK(\"http://example.com\")",
    "\t=1",
    "\r=1",
    "   =1+1",
])
def test_formula_triggers_are_neutralized(value):

    assert neutralize_formula(value) == "'" + value


@pytest.mark.parametrize("value, expected", [
    ("CSAI203", "CSAI203"),
    ("B-", "B-"),
    ("Data Structures", "Data Structures"),
    (3, 3),
    (None, ""),
])
def test_safe_values_are_unchanged(value, expected):

    assert neutralize_formula(value) == expected


def test_csv_has_header_and_rows_in_term_order():

    repository = FakeCompletedCourseRepository([
        record(2, "CSAI102", "Object-Oriented Programming", "Spring 2026", date(2026, 2, 8), "B+"),
        record(1, "CSAI101", "Introduction to Programming", "Fall 2025", date(2025, 9, 21), "A"),
    ])

    rows = parse(AcademicRecordExportService(repository).build_csv(7))

    assert tuple(rows[0]) == CSV_HEADERS
    assert rows[1] == ["CSAI101", "Introduction to Programming", "Fall 2025", "2025-09-21", "3", "3", "A"]
    assert rows[2] == ["CSAI102", "Object-Oriented Programming", "Spring 2026", "2026-02-08", "3", "3", "B+"]
    assert len(rows) == 3


def test_export_only_reads_the_requested_student():

    repository = FakeCompletedCourseRepository([])

    AcademicRecordExportService(repository).build_csv(42)

    assert repository.requested_student_ids == [42]


def test_injected_formula_in_course_title_is_not_executable():

    repository = FakeCompletedCourseRepository([
        record(1, "X100", "=HYPERLINK(\"http://evil.test\",\"click\")",
               "Fall 2025", date(2025, 9, 21), "A"),
    ])

    rows = parse(AcademicRecordExportService(repository).build_csv(7))

    assert rows[1][1].startswith("'=")
    assert not any(cell.startswith(("=", "+", "-", "@")) for cell in rows[1])


def test_commas_quotes_and_newlines_are_quoted_safely():

    title = 'Ethics, Law "and" Society\nPart 1'

    repository = FakeCompletedCourseRepository([
        record(1, "HUM100", title, "Fall 2025", date(2025, 9, 21), "A"),
    ])

    rows = parse(AcademicRecordExportService(repository).build_csv(7))

    assert rows[1][1] == title
    assert len(rows) == 2


def test_empty_record_exports_header_only():

    csv_text = AcademicRecordExportService(
        FakeCompletedCourseRepository([])
    ).build_csv(7)

    assert parse(csv_text) == [list(CSV_HEADERS)]


@pytest.mark.parametrize("number, expected", [
    ("20240002", "academic_record_20240002.csv"),
    ("2024/00\"02", "academic_record_20240002.csv"),
    ("", "academic_record.csv"),
    (None, "academic_record.csv"),
])
def test_filename_is_sanitized(number, expected):

    assert AcademicRecordExportService.build_filename(number) == expected
