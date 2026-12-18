from unittest.mock import Mock

import pytest
from flask import render_template

from src.app.repositories.admin_report_repository import AdminReportRepository
from src.app.services.admin_report_service import AdminReportService


def section(course_id=1, term_id=3, capacity=30, seats=8, active=True, course_active=True):
    return {
        "course_id": course_id, "term_id": term_id, "term_name": f"Term {term_id}",
        "course_code": f"C{course_id}", "course_title": "Course",
        "capacity": capacity, "available_seats": seats,
        "is_active": active, "course_is_active": course_active,
        "section_number": "01",
    }


@pytest.fixture
def service():
    sections, reports = Mock(), Mock()
    sections.term_options.return_value = [
        {"term_id": 3, "term_name": "Term 3"}, {"term_id": 2, "term_name": "Term 2"},
    ]
    sections.list_admin_sections.return_value = []
    reports.course_demand.return_value = []
    reports.section_demand.return_value = []
    return AdminReportService(sections, reports)


def test_offering_totals_distinguish_unknown_zero_and_partial_availability():
    rows = [
        section(seats=0),
        section(capacity=20, seats=None, active=False),
        section(course_id=2, seats=None),
        section(course_id=3, seats=0),
    ]
    first, unknown, zero = AdminReportService.summarize_offerings(rows)
    assert first["capacity"] == 50
    assert first["section_count"] == 2
    assert first["active_section_count"] == 1
    assert first["known_available_seats"] == 0
    assert first["unknown_seat_sections"] == 1
    assert unknown["known_available_seats"] is None
    assert unknown["unknown_seat_sections"] == 1
    assert zero["known_available_seats"] == 0
    assert zero["unknown_seat_sections"] == 0


def test_offering_summary_groups_by_course_and_term():
    rows = [section(term_id=3), section(term_id=2),
            section(term_id=3, course_id=2, course_active=False),
            section(term_id=3, seats=3)]
    groups = AdminReportService.summarize_offerings(rows)
    assert len(groups) == 3
    assert groups[0]["capacity"] == 60
    assert groups[0]["known_available_seats"] == 11
    assert groups[1]["term_name"] == "Term 2"
    assert groups[2]["active_section_count"] == 0


def test_default_offering_report_reads_all_terms(service):
    service.sections.list_admin_sections.return_value = [section()]
    report = service.generate()
    service.sections.list_admin_sections.assert_called_once_with(None)
    service.reports.course_demand.assert_not_called()
    assert report["course_rows"][0]["capacity"] == 30
    assert report["section_rows"] == [section()]


def test_term_filter_normalizes_numeric_id(service):
    assert service.generate("offerings", "03")["selected_term"] == "3"
    service.sections.list_admin_sections.assert_called_once_with(3)


def test_demand_report_uses_both_aggregates(service):
    course_rows = [{"course_code": "C1", "plan_count": 2, "student_count": 1}]
    section_rows = [{"section_number": "01", "plan_count": 2, "student_count": 1}]
    service.reports.course_demand.return_value = course_rows
    service.reports.section_demand.return_value = section_rows
    result = service.generate("demand", "3")
    service.reports.course_demand.assert_called_once_with(3)
    service.reports.section_demand.assert_called_once_with(3)
    service.sections.list_admin_sections.assert_not_called()
    assert result["course_rows"] == course_rows
    assert result["section_rows"] == section_rows


@pytest.mark.parametrize("term", ["-1", "0", "999", "1 OR 1=1", "1.5", "9" * 100])
def test_invalid_term_rejected_before_report_queries(service, term):
    assert service.generate("demand", term)["error"] == "Select a valid academic term."
    service.reports.course_demand.assert_not_called()
    service.reports.section_demand.assert_not_called()
    service.sections.list_admin_sections.assert_not_called()


def test_invalid_report_type_rejected(service):
    assert service.generate("not-a-report")["error"] == "Select a valid report type."
    service.sections.list_admin_sections.assert_not_called()
    service.reports.course_demand.assert_not_called()


@pytest.mark.parametrize("method", ["course_demand", "section_demand"])
def test_report_repository_uses_distinct_plan_and_student_counts_and_bound_term(method):
    repository = AdminReportRepository()
    repository.fetch_all = Mock(return_value=[])
    getattr(repository, method)(3)
    sql, params = repository.fetch_all.call_args.args
    assert "COUNT(DISTINCT p.plan_id)" in sql
    assert "COUNT(DISTINCT p.student_id)" in sql
    assert "s.term_id = p.term_id" in sql
    assert "WHERE s.term_id = %s" in sql
    assert params == (3,)
    getattr(repository, method)()
    sql, params = repository.fetch_all.call_args.args
    assert "WHERE s.term_id = %s" not in sql
    assert params == ()


@pytest.mark.parametrize("kind,message", [
    ("offerings", "No course or section report data was found"),
    ("demand", "No planning-demand data is available"),
])
def test_empty_reports_show_informative_message(app, service, kind, message):
    with app.test_request_context():
        html = render_template("admin/reports.html", **service.generate(kind, "3"))
    assert message in html
    assert 'value="3" selected' in html


def test_report_template_displays_unknown_and_zero_separately(app, service):
    service.sections.list_admin_sections.return_value = [
        section(seats=None), section(course_id=2, capacity=0, seats=0),
    ]
    with app.test_request_context():
        html = render_template("admin/reports.html", **service.generate())
    assert "<td>Unknown</td>" in html
    assert "<td>0</td>" in html
    assert "Known available seats" in html
