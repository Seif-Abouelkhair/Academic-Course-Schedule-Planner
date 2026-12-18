from contextlib import contextmanager
from unittest.mock import Mock

import pytest

from src.app.services.academic_rule_errors import AcademicRuleError
from src.app.services.admin_prerequisite_service import AdminPrerequisiteService
from src.app.services.grading_rule_service import GradingRuleService

SCALE = {"scale_id": 1, "scale_name": "Standard", "repeat_policy": "all_attempts", "is_active": 1}
A = {"letter_grade": "A", "grade_points": "4.00", "min_percentage": "50.00",
     "max_percentage": "100.00", "include_in_gpa": "1", "earns_credit": "1"}
F = {"letter_grade": "F", "grade_points": "0.00", "min_percentage": "0.00",
     "max_percentage": "49.99", "include_in_gpa": "1", "earns_credit": "0"}


def mock_repo():
    repo = Mock()
    @contextmanager
    def transaction():
        yield
    repo.transaction.side_effect = transaction
    return repo


@pytest.fixture
def prerequisites():
    repo, grading, audit = mock_repo(), Mock(), Mock()
    repo.courses.return_value = [{"course_id": i} for i in (1, 2, 3)]
    repo.relationships.return_value = []
    grading.scales.return_value = [SCALE]
    grading.entries.return_value = [A, F]
    return AdminPrerequisiteService(repo, grading, audit)


def edge(course, prerequisite, active=1):
    return {"course_id": course, "prerequisite_course_id": prerequisite,
            "minimum_grade": "A", "is_active": active}


def test_self_prerequisite_is_rejected(prerequisites):
    with pytest.raises(AcademicRuleError, match="own prerequisite"):
        prerequisites.save(1, 2, 2, "A", "1", True)


@pytest.mark.parametrize("edges", [[edge(2, 1)], [edge(2, 3), edge(3, 1)]])
def test_direct_and_indirect_cycles_are_rejected(prerequisites, edges):
    prerequisites.repository.relationships.return_value = edges
    with pytest.raises(AcademicRuleError, match="Circular"):
        prerequisites.save(1, 1, 2, "A", "1", True)
    prerequisites.repository.save.assert_not_called()
    prerequisites.audit.record.assert_not_called()


def test_inactive_edges_do_not_create_cycles(prerequisites):
    prerequisites.repository.relationships.return_value = [edge(2, 1, 0)]
    prerequisites.save(9, 1, 2, "A", "1", True)
    prerequisites.repository.save.assert_called_once_with(1, 2, "A", True, True)
    assert prerequisites.audit.record.call_args.args[:4] == (9, "prerequisite", "1:2", "create")


def test_invalid_minimum_grade_rejected(prerequisites):
    with pytest.raises(AcademicRuleError, match="Minimum grade"):
        prerequisites.save(1, 1, 2, "Z", "1", True)


def test_duplicate_prerequisite_rejected(prerequisites):
    prerequisites.repository.relationships.return_value = [edge(1, 2)]
    with pytest.raises(AcademicRuleError, match="already exists"):
        prerequisites.save(1, 1, 2, "A", "1", True)


def test_deactivation_records_before_and_after(prerequisites):
    prerequisites.repository.relationships.return_value = [edge(1, 2)]
    prerequisites.save(7, 1, 2, "A", "0", False)
    before, after = prerequisites.audit.record.call_args.args[-2:]
    assert before["is_active"] == 1 and after["is_active"] is False
    assert prerequisites.audit.record.call_args.args[3] == "deactivate"


def test_reactivation_checks_graph_again(prerequisites):
    prerequisites.repository.relationships.return_value = [edge(1, 2, 0), edge(2, 1)]
    with pytest.raises(AcademicRuleError, match="Circular"):
        prerequisites.save(1, 1, 2, "A", "1", False)


@pytest.fixture
def grading():
    repo = mock_repo()
    repo.scales.return_value = [SCALE]
    repo.entries.return_value = [A, F]
    repo.referenced_grades.return_value = ({"A"}, {"F"})
    return GradingRuleService(repo, Mock())


@pytest.mark.parametrize("change", [
    {"grade_points": "-1"}, {"grade_points": "100"}, {"grade_points": "4.123"},
    {"min_percentage": "101"}, {"max_percentage": "49"},
    {"letter_grade": ""}, {"include_in_gpa": "bad"}, {"earns_credit": "bad"},
])
def test_bad_grade_definition_rejected(grading, change):
    with pytest.raises(AcademicRuleError):
        grading.save(1, SCALE, [{**A, **change}, F], 1)
    grading.repository.save_scale.assert_not_called()


def test_overlapping_grade_ranges_rejected(grading):
    with pytest.raises(AcademicRuleError, match="overlap"):
        grading.save(1, SCALE, [A, {**F, "max_percentage": "50"}], 1)


def test_duplicate_grade_rejected(grading):
    with pytest.raises(AcademicRuleError, match="Duplicate"):
        grading.save(1, SCALE, [A, {**F, "letter_grade": " a "}], 1)


def test_referenced_grade_cannot_be_removed(grading):
    with pytest.raises(AcademicRuleError, match="cannot be removed"):
        grading.save(1, SCALE, [A], 1)


def test_historical_passing_rule_cannot_change(grading):
    with pytest.raises(AcademicRuleError, match="Earned-credit"):
        grading.save(1, SCALE, [{**A, "earns_credit": "0"}, F], 1)


def test_unknown_repeat_policy_rejected(grading):
    with pytest.raises(AcademicRuleError, match="repeat-course"):
        grading.save(1, {**SCALE, "repeat_policy": "unknown"}, [A, F])


def test_policy_and_audit_are_saved(grading):
    grading.repository.save_scale.return_value = 1
    assert grading.save(4, {**SCALE, "repeat_policy": "latest_attempt"}, [A, F], 1) == 1
    assert grading.repository.save_scale.call_args.args[3] == "latest_attempt"
    assert grading.audit.record.call_args.args[:4] == (4, "grade_scale", 1, "update")


def test_activation_requires_confirmation(grading):
    with pytest.raises(AcademicRuleError, match="Confirm"):
        grading.activate(1, 1, "")
    grading.repository.activate.assert_not_called()


def test_activation_keeps_one_active_scale(grading):
    grading.activate(1, 1, "yes")
    grading.repository.activate.assert_called_once_with(1)
    assert grading.audit.record.call_args.args[3] == "activate"
