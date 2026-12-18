from unittest.mock import Mock, patch

import pytest

from mysql.connector.errors import IntegrityError

from src.app.models.completed_course import CompletedCourse
from src.app.repositories.completed_course_repository import (
    CompletedCourseRepository
)


@pytest.fixture
def repository():

    return CompletedCourseRepository()


@pytest.fixture
def database():

    db = Mock()
    cursor = Mock()

    db.cursor.return_value = cursor

    cursor.lastrowid = 12
    cursor.rowcount = 1

    cursor.fetchone.return_value = None
    cursor.fetchall.return_value = []

    with patch(
        "src.app.repositories.base_repository.get_db",
        return_value=db
    ):

        yield db, cursor


@pytest.fixture
def record():

    return CompletedCourse(
        completed_course_id=12,
        student_id=1,
        course_id=4,
        term_id=3,
        grade="A",
        earned_credits=3
    )


def get_executed_query(cursor):

    query, params = cursor.execute.call_args.args

    normalized_query = " ".join(query.split())

    return normalized_query, params


# Academic record retrieval

def test_find_by_student_id(repository, database):

    db, cursor = database

    records = [
        {"completed_course_id": 1, "student_id": 1},
        {"completed_course_id": 2, "student_id": 1}
    ]

    cursor.fetchall.return_value = records

    result = repository.find_by_student_id(1)

    query, params = get_executed_query(cursor)

    assert result == records
    assert "WHERE cc.student_id = %s" in query
    assert params == (1,)

    db.cursor.assert_called_once_with(dictionary=True)
    cursor.close.assert_called_once()


def test_find_by_student_id_empty(repository, database):

    db, cursor = database

    assert repository.find_by_student_id(999) == []

    cursor.close.assert_called_once()


def test_find_by_id(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "completed_course_id": 12,
        "student_id": 1
    }

    result = repository.find_by_id(12, 1)

    query, params = get_executed_query(cursor)

    assert result["completed_course_id"] == 12

    assert "cc.completed_course_id = %s" in query
    assert "AND cc.student_id = %s" in query
    assert params == (12, 1)

    cursor.close.assert_called_once()


def test_find_by_id_unowned_record(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = None

    result = repository.find_by_id(12, 2)

    query, params = get_executed_query(cursor)

    assert result is None
    assert "AND cc.student_id = %s" in query
    assert params == (12, 2)

    cursor.close.assert_called_once()


# Duplicate attempt checks

def test_attempt_exists(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "completed_course_id": 12
    }

    result = repository.attempt_exists(1, 4, 3)

    query, params = get_executed_query(cursor)

    assert result is True
    assert "student_id = %s" in query
    assert "course_id = %s" in query
    assert "term_id = %s" in query
    assert params == (1, 4, 3)

    cursor.close.assert_called_once()


def test_attempt_does_not_exist(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = None

    assert repository.attempt_exists(1, 4, 3) is False

    cursor.close.assert_called_once()


def test_attempt_excludes_current_record(repository, database):

    db, cursor = database

    repository.attempt_exists(
        1, 4, 3,
        exclude_record_id=12
    )

    query, params = get_executed_query(cursor)

    assert "completed_course_id != %s" in query
    assert params == (1, 4, 3, 12)

    cursor.close.assert_called_once()


# Course retrieval

def test_get_courses(repository, database):

    db, cursor = database

    cursor.fetchall.return_value = [
        {"course_id": 4, "course_code": "CSAI203"}
    ]

    result = repository.get_courses()

    query, params = get_executed_query(cursor)

    assert len(result) == 1
    assert "FROM Courses" in query
    assert "ORDER BY course_code ASC" in query
    assert params == ()

    cursor.close.assert_called_once()


def test_find_course_by_id(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "course_id": 4,
        "credit_hours": 3
    }

    result = repository.find_course_by_id(4)

    query, params = get_executed_query(cursor)

    assert result["course_id"] == 4
    assert "WHERE course_id = %s" in query
    assert params == (4,)

    cursor.close.assert_called_once()


# Academic term retrieval

def test_get_academic_terms(repository, database):

    db, cursor = database

    cursor.fetchall.return_value = [
        {"term_id": 3, "term_name": "Fall 2026"}
    ]

    result = repository.get_academic_terms()

    query, params = get_executed_query(cursor)

    assert len(result) == 1
    assert "FROM AcademicTerms" in query
    assert "ORDER BY start_date DESC" in query
    assert params == ()

    cursor.close.assert_called_once()


def test_find_term_by_id(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "term_id": 3,
        "term_name": "Fall 2026"
    }

    result = repository.find_term_by_id(3)

    query, params = get_executed_query(cursor)

    assert result["term_id"] == 3
    assert "WHERE term_id = %s" in query
    assert params == (3,)

    cursor.close.assert_called_once()


# Grading scale retrieval

def test_get_active_grade_scales(repository, database):

    db, cursor = database

    cursor.fetchall.return_value = [
        {"scale_id": 1, "scale_name": "Standard 4.0 Scale"}
    ]

    result = repository.get_active_grade_scales()

    query, params = get_executed_query(cursor)

    assert len(result) == 1
    assert "WHERE is_active = 1" in query
    assert params == ()

    cursor.close.assert_called_once()


def test_get_grade_entries(repository, database):

    db, cursor = database

    cursor.fetchall.return_value = [
        {"letter_grade": "A"},
        {"letter_grade": "B"}
    ]

    result = repository.get_grade_entries(1)

    query, params = get_executed_query(cursor)

    assert len(result) == 2
    assert "FROM GradeScaleEntries" in query
    assert "WHERE scale_id = %s" in query
    assert params == (1,)

    cursor.close.assert_called_once()


def test_find_grade(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "letter_grade": "A",
        "grade_points": 4
    }

    result = repository.find_grade(1, "A")

    query, params = get_executed_query(cursor)

    assert result["letter_grade"] == "A"
    assert "scale_id = %s" in query
    assert "AND letter_grade = %s" in query
    assert params == (1, "A")

    cursor.close.assert_called_once()


# Academic program retrieval

def test_get_program_requirements(repository, database):

    db, cursor = database

    cursor.fetchone.return_value = {
        "program_id": 1,
        "required_credit_hours": 144
    }

    result = repository.get_program_requirements(1)

    query, params = get_executed_query(cursor)

    assert result["required_credit_hours"] == 144
    assert "INNER JOIN AcademicPrograms" in query
    assert "WHERE s.student_id = %s" in query
    assert params == (1,)

    cursor.close.assert_called_once()


# Create operations

def test_create_commits_transaction(
    repository, database, record
):

    db, cursor = database

    result = repository.create(record)

    query, params = get_executed_query(cursor)

    assert result == 12
    assert "INSERT INTO CompletedCourses" in query
    assert params == (1, 4, 3, "A", 3)

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
    cursor.close.assert_called_once()


def test_create_rolls_back_transaction(
    repository, database, record
):

    db, cursor = database

    cursor.execute.side_effect = IntegrityError(
        "Duplicate entry"
    )

    with pytest.raises(IntegrityError):

        repository.create(record)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    cursor.close.assert_called_once()


# Update operations

def test_update_commits_transaction(
    repository, database, record
):

    db, cursor = database

    record.grade = "B"

    result = repository.update(record)

    query, params = get_executed_query(cursor)

    assert result == 1
    assert "UPDATE CompletedCourses" in query
    assert "WHERE completed_course_id = %s" in query
    assert "AND student_id = %s" in query
    assert params == (4, 3, "B", 3, 12, 1)

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
    cursor.close.assert_called_once()


def test_update_failed_grade(
    repository, database, record
):

    db, cursor = database

    record.grade = "F"
    record.earned_credits = 0

    repository.update(record)

    query, params = get_executed_query(cursor)

    assert params == (4, 3, "F", 0, 12, 1)

    db.commit.assert_called_once()
    cursor.close.assert_called_once()


def test_update_zero_affected_rows(
    repository, database, record
):

    db, cursor = database

    cursor.rowcount = 0

    result = repository.update(record)

    assert result == 0

    db.commit.assert_called_once()
    cursor.close.assert_called_once()


def test_update_rolls_back_transaction(
    repository, database, record
):

    db, cursor = database

    cursor.execute.side_effect = IntegrityError(
        "Duplicate entry"
    )

    with pytest.raises(IntegrityError):

        repository.update(record)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    cursor.close.assert_called_once()


# Delete operations

def test_delete_commits_transaction(repository, database):

    db, cursor = database

    result = repository.delete(12, 1)

    query, params = get_executed_query(cursor)

    assert result == 1
    assert "DELETE FROM CompletedCourses" in query
    assert "WHERE completed_course_id = %s" in query
    assert "AND student_id = %s" in query
    assert params == (12, 1)

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
    cursor.close.assert_called_once()


def test_delete_zero_affected_rows(repository, database):

    db, cursor = database

    cursor.rowcount = 0

    result = repository.delete(12, 2)

    query, params = get_executed_query(cursor)

    assert result == 0
    assert params == (12, 2)

    db.commit.assert_called_once()
    cursor.close.assert_called_once()


def test_delete_rolls_back_transaction(repository, database):

    db, cursor = database

    cursor.execute.side_effect = IntegrityError(
        "Integrity constraint"
    )

    with pytest.raises(IntegrityError):

        repository.delete(12, 1)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    cursor.close.assert_called_once()


# BaseRepository error handling

def test_fetch_one_closes_cursor_on_error(
    repository, database
):

    db, cursor = database

    cursor.execute.side_effect = RuntimeError(
        "Database error"
    )

    with pytest.raises(RuntimeError):

        repository.find_by_id(12, 1)

    cursor.close.assert_called_once()


def test_fetch_all_closes_cursor_on_error(
    repository, database
):

    db, cursor = database

    cursor.execute.side_effect = RuntimeError(
        "Database error"
    )

    with pytest.raises(RuntimeError):

        repository.find_by_student_id(1)

    cursor.close.assert_called_once()


@pytest.mark.parametrize(
    "operation",
    ["create", "update", "delete"]
)
def test_commit_failure_rolls_back(
    repository, database, record, operation
):

    db, cursor = database

    db.commit.side_effect = RuntimeError(
        "Commit failed"
    )

    with pytest.raises(RuntimeError):

        if operation == "create":

            repository.create(record)

        elif operation == "update":

            repository.update(record)

        else:

            repository.delete(12, 1)

    db.commit.assert_called_once()
    db.rollback.assert_called_once()
    cursor.close.assert_called_once()

def test_find_course_by_id_can_lock_credit_hours_for_record_write(repository, database):
    db, cursor = database
    cursor.fetchone.return_value = {"course_id": 4, "credit_hours": 3}
    assert repository.find_course_by_id(4, lock=True)["credit_hours"] == 3
    query, params = get_executed_query(cursor)
    assert "FOR SHARE" in query
    assert params == (4,)
    db.commit.assert_not_called()
    db.rollback.assert_not_called()
    cursor.close.assert_called_once()
