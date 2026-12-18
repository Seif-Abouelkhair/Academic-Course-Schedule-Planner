"""Integration checks for the Phase 5 schema, using the isolated test DB."""
from uuid import uuid4

import pytest
from mysql.connector import Error

from src.app.database import get_db


@pytest.fixture
def db_cursor(app):
    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            yield db, cursor
        finally:
            # None of these tests should change the seed data.
            db.rollback()
            cursor.close()


def insert_section(cursor, capacity, available_seats):
    cursor.execute(
        "SELECT course_id, term_id FROM Sections ORDER BY section_id LIMIT 1"
    )
    existing = cursor.fetchone()
    cursor.execute(
        """
        INSERT INTO Sections
            (course_id, term_id, section_number, capacity, available_seats)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            existing["course_id"],
            existing["term_id"],
            "P5-" + uuid4().hex[:16],
            capacity,
            available_seats,
        ),
    )
    return cursor.lastrowid


def test_zero_capacity_is_valid(db_cursor):
    _, cursor = db_cursor
    section_id = insert_section(cursor, 0, 0)
    cursor.execute(
        """
        SELECT capacity, available_seats, is_active, delivery_mode
        FROM Sections WHERE section_id = %s
        """,
        (section_id,),
    )
    assert cursor.fetchone() == {
        "capacity": 0,
        "available_seats": 0,
        "is_active": 1,
        "delivery_mode": None,
    }


@pytest.mark.parametrize("capacity, available_seats", [(-1, None), (0, 1)])
def test_invalid_capacity_or_seats_rejected(db_cursor, capacity, available_seats):
    _, cursor = db_cursor
    with pytest.raises(Error) as exc:
        insert_section(cursor, capacity, available_seats)
    # MySQL's check-constraint violation error.
    assert exc.value.errno == 3819


def test_default_grade_policy_preserves_phase4_behavior(db_cursor):
    _, cursor = db_cursor
    cursor.execute(
        """
        SELECT gs.repeat_policy, ge.letter_grade,
               ge.include_in_gpa, ge.earns_credit
        FROM GradeScales gs
        JOIN GradeScaleEntries ge ON gs.scale_id = ge.scale_id
        WHERE gs.is_active = TRUE
        """
    )
    grades = cursor.fetchall()
    assert grades
    assert any(grade["letter_grade"] == "F" for grade in grades)
    for grade in grades:
        assert grade["repeat_policy"] == "all_attempts"
        assert grade["include_in_gpa"] == 1
        assert grade["earns_credit"] == (grade["letter_grade"] != "F")


def test_prerequisite_status_can_be_changed_without_deletion(db_cursor):
    _, cursor = db_cursor
    cursor.execute(
        """
        SELECT course_id, prerequisite_course_id, is_active
        FROM Prerequisites ORDER BY course_id, prerequisite_course_id LIMIT 1
        """
    )
    row = cursor.fetchone()
    assert row is not None
    assert row["is_active"] == 1
    ids = (row["course_id"], row["prerequisite_course_id"])
    cursor.execute(
        """
        UPDATE Prerequisites SET is_active = FALSE
        WHERE course_id = %s AND prerequisite_course_id = %s
        """,
        ids,
    )
    cursor.execute(
        """
        SELECT is_active FROM Prerequisites
        WHERE course_id = %s AND prerequisite_course_id = %s
        """,
        ids,
    )
    assert cursor.fetchone() == {"is_active": 0}


def test_rule_audit_tracks_admin_and_rolls_back(db_cursor):
    db, cursor = db_cursor
    cursor.execute("SELECT admin_id FROM Administrators ORDER BY admin_id LIMIT 1")
    admin_id = cursor.fetchone()["admin_id"]
    key = "schema-test-" + uuid4().hex
    cursor.execute(
        """
        INSERT INTO AcademicRuleAudit
            (admin_id, entity_type, entity_key, operation, before_data, after_data)
        VALUES (%s, 'prerequisite', %s, 'deactivate',
                JSON_OBJECT('is_active', 1), JSON_OBJECT('is_active', 0))
        """,
        (admin_id, key),
    )
    audit_id = cursor.lastrowid
    cursor.execute(
        """
        SELECT admin_id, changed_at, operation FROM AcademicRuleAudit
        WHERE audit_id = %s
        """,
        (audit_id,),
    )
    row = cursor.fetchone()
    assert row["admin_id"] == admin_id
    assert row["changed_at"] is not None
    assert row["operation"] == "deactivate"

    db.rollback()
    cursor.execute(
        "SELECT audit_id FROM AcademicRuleAudit WHERE audit_id = %s", (audit_id,)
    )
    assert cursor.fetchone() is None
