from datetime import date
from unittest.mock import Mock, patch

import pytest

from mysql.connector.errors import IntegrityError

from src.app.models.semester_plan import SemesterPlan
from src.app.repositories.repository_factory import RepositoryFactory
from src.app.repositories.section_repository import SectionRepository
from src.app.repositories.semester_plan_repository import (
    SemesterPlanRepository
)


@pytest.fixture
def database():

    db = Mock()
    cursor = Mock()

    db.cursor.return_value = cursor

    cursor.lastrowid = 10
    cursor.rowcount = 1
    cursor.fetchone.return_value = None
    cursor.fetchall.return_value = []

    with patch(
        "src.app.repositories.base_repository.get_db",
        return_value=db
    ):
        yield db, cursor


def normalized(query):

    return " ".join(query.split())


def executed(cursor):

    return [
        (normalized(call.args[0]), call.args[1])
        for call in cursor.execute.call_args_list
    ]


def test_factory_creates_planner_repositories():

    assert isinstance(
        RepositoryFactory.create_semester_plan_repository(),
        SemesterPlanRepository
    )
    assert isinstance(
        RepositoryFactory.create_section_repository(),
        SectionRepository
    )


def test_find_by_id_is_restricted_to_owner(database):

    _, cursor = database

    SemesterPlanRepository().find_by_id(3, 2)

    query, params = executed(cursor)[0]

    assert "WHERE sp.plan_id = %s AND sp.student_id = %s" in query
    assert params == (3, 2)


def test_find_by_student_id_filters_by_student(database):

    _, cursor = database

    SemesterPlanRepository().find_by_student_id(2)

    query, params = executed(cursor)[0]

    assert "WHERE sp.student_id = %s" in query
    assert params == (2,)


def test_available_terms_exclude_ended_terms(database):

    _, cursor = database

    SemesterPlanRepository().get_available_terms(date(2026, 12, 5))

    query, params = executed(cursor)[0]

    assert "WHERE end_date >= %s" in query
    assert params == (date(2026, 12, 5),)


def test_create_preferred_plan_clears_other_preferences(database):

    db, cursor = database

    plan = SemesterPlan(
        student_id=2,
        term_id=3,
        plan_name="Main",
        is_preferred=True
    )

    plan_id = SemesterPlanRepository().create(plan)

    statements = executed(cursor)

    assert plan_id == 10
    assert statements[0][0].startswith("UPDATE SemesterPlans")
    assert statements[0][1] == (2, 3)
    assert statements[1][0].startswith("INSERT INTO SemesterPlans")
    assert statements[1][1] == (2, 3, "Main", True)
    db.commit.assert_called_once()


def test_create_rolls_back_on_error(database):

    db, cursor = database

    cursor.execute.side_effect = IntegrityError("duplicate")

    with pytest.raises(IntegrityError):
        SemesterPlanRepository().create(
            SemesterPlan(student_id=2, term_id=3, plan_name="Main")
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    cursor.close.assert_called_once()


def test_set_preferred_is_scoped_to_student_and_term(database):

    db, cursor = database

    SemesterPlanRepository().set_preferred(3, 2, 3)

    query, params = executed(cursor)[0]

    assert "WHERE student_id = %s AND term_id = %s" in query
    assert params == (3, 2, 3)
    db.commit.assert_called_once()


def test_add_section_only_inserts_into_owned_plan(database):

    db, cursor = database

    SemesterPlanRepository().add_section(3, 2, 12)

    statements = executed(cursor)

    assert statements[0][0].startswith("INSERT INTO PlannedSections")
    assert "WHERE sp.plan_id = %s AND sp.student_id = %s" in statements[0][0]
    assert statements[0][1] == (12, 3, 2)
    assert statements[1][0].startswith("UPDATE SemesterPlans")
    db.commit.assert_called_once()


def test_add_section_to_foreign_plan_inserts_nothing(database):

    db, cursor = database

    cursor.rowcount = 0

    assert SemesterPlanRepository().add_section(1, 2, 12) == 0
    assert len(executed(cursor)) == 1


def test_remove_section_is_restricted_to_owner(database):

    db, cursor = database

    SemesterPlanRepository().remove_section(3, 2, 12)

    query, params = executed(cursor)[0]

    assert query.startswith("DELETE ps FROM PlannedSections")
    assert "AND sp.student_id = %s" in query
    assert params == (3, 12, 2)
    db.commit.assert_called_once()


def test_replace_section_commits_both_changes(database):

    db, cursor = database

    assert SemesterPlanRepository().replace_section(3, 2, 1, 2) is True

    statements = executed(cursor)

    assert statements[0][1] == (3, 1, 2)
    assert statements[1][1] == (2, 3, 2)
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_replace_section_rolls_back_when_insert_fails(database):

    db, cursor = database

    def execute(query, params):

        if "INSERT INTO PlannedSections" in query:
            raise IntegrityError("foreign key")

    cursor.execute.side_effect = execute

    with pytest.raises(IntegrityError):
        SemesterPlanRepository().replace_section(3, 2, 1, 999)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_replace_section_rolls_back_when_original_missing(database):

    db, cursor = database

    cursor.rowcount = 0

    assert SemesterPlanRepository().replace_section(3, 2, 1, 2) is False

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_get_meeting_times_uses_placeholders(database):

    _, cursor = database

    SectionRepository().get_meeting_times([1, "5", 11])

    query, params = executed(cursor)[0]

    assert "WHERE section_id IN (%s, %s, %s)" in query
    assert params == (1, 5, 11)


def test_get_meeting_times_with_no_sections(database):

    _, cursor = database

    assert SectionRepository().get_meeting_times([]) == []
    cursor.execute.assert_not_called()


def test_active_sections_filter_active_course_and_section(database):

    _, cursor = database

    SectionRepository().find_active_by_term(3)

    query, params = executed(cursor)[0]

    assert "s.is_active = 1" in query
    assert "c.is_active = 1" in query
    assert params == (3,)
