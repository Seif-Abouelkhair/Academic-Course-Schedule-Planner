from decimal import Decimal
import re

from src.app.database import get_db
from src.app.services.academic_record_service import AcademicRecordService
from src.app.services.gpa_service import GPAService
from src.app.services.progress_service import ProgressService


def execute(app, statement, params=(), write=False):
    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(statement, params)
            if write:
                db.commit()
                return cursor.lastrowid
            return cursor.fetchall()
        finally:
            cursor.close()


def login(client):
    token = re.search(rb'name="csrf_token"\s+value="([^"]+)"',
                      client.get("/auth/login").data).group(1).decode()
    assert client.post("/auth/login", data={"email": "mohab@example.com",
        "password": "Planner123!", "csrf_token": token}).status_code == 302


def test_active_repeat_policy_and_grade_exclusion(app, client):
    scale = execute(app, "SELECT scale_id,repeat_policy FROM GradeScales WHERE is_active=TRUE")[0]
    sid = scale["scale_id"]
    previous = execute(app, "SELECT include_in_gpa FROM GradeScaleEntries WHERE scale_id=%s AND letter_grade='F'",
                       (sid,))[0]["include_in_gpa"]
    record = None
    try:
        record = execute(app, """INSERT INTO CompletedCourses
            (student_id,course_id,term_id,grade,earned_credits) VALUES (1,1,3,'F',0)""", write=True)
        for policy, expected in (("all_attempts", "3.04"), ("latest_attempt", "2.88"),
                                 ("best_attempt", "3.55")):
            execute(app, "UPDATE GradeScales SET repeat_policy=%s WHERE scale_id=%s", (policy,sid), True)
            with app.app_context():
                service = GPAService()
                assert service.calculate_cumulative_gpa(1)["gpa"] == Decimal(expected)
                assert service.calculate_semester_gpa(1,3)["gpa"] == 0
        execute(app, "UPDATE GradeScaleEntries SET include_in_gpa=FALSE WHERE scale_id=%s AND letter_grade='F'", (sid,), True)
        with app.app_context():
            assert GPAService().calculate_semester_gpa(1,3)["gpa"] is None
        login(client)
        page = client.get("/student/completed-courses?term_id=3")
        assert page.status_code == 200
        assert b"Semester GPA cannot yet be calculated" in page.data
        assert b"configured grade-inclusion policy" in page.data
        assert b"Unmet Prerequisite Requirements" in page.data
    finally:
        if record:
            execute(app, "DELETE FROM CompletedCourses WHERE completed_course_id=%s", (record,), True)
        execute(app, "UPDATE GradeScaleEntries SET include_in_gpa=%s WHERE scale_id=%s AND letter_grade='F'", (previous,sid), True)
        execute(app, "UPDATE GradeScales SET repeat_policy=%s WHERE scale_id=%s", (scale["repeat_policy"],sid), True)


def test_non_gpa_passing_grade_still_earns_credit(app):
    sid = execute(app, "SELECT scale_id FROM GradeScales WHERE is_active=TRUE")[0]["scale_id"]
    original_minimum = execute(app, "SELECT min_percentage FROM GradeScaleEntries WHERE scale_id=%s AND letter_grade='F'", (sid,))[0]["min_percentage"]
    entry_id = None
    try:
        execute(app, "UPDATE GradeScaleEntries SET min_percentage=0.01 WHERE scale_id=%s AND letter_grade='F'", (sid,), True)
        entry_id = execute(app, """INSERT INTO GradeScaleEntries
            (scale_id,letter_grade,grade_points,min_percentage,max_percentage,include_in_gpa,earns_credit)
            VALUES (%s,'P5PASS',0,0,0,FALSE,TRUE)""", (sid,), True)
        with app.app_context():
            success, _ = AcademicRecordService().add_completed_course(1, 4, 3, "P5PASS")
            assert success
        with app.app_context():
            assert GPAService().calculate_semester_gpa(1,3)["gpa"] is None
            progress = ProgressService().get_academic_progress(1)
            assert progress["earned_credit_hours"] == 21
        assert execute(app, "SELECT earned_credits FROM CompletedCourses WHERE student_id=1 AND course_id=4 AND term_id=3")[0]["earned_credits"] == 3
    finally:
        if entry_id:
            execute(app, "DELETE FROM CompletedCourses WHERE student_id=1 AND course_id=4 AND term_id=3 AND grade='P5PASS'", write=True)
            execute(app, "DELETE FROM GradeScaleEntries WHERE entry_id=%s", (entry_id,), True)
        execute(app, "UPDATE GradeScaleEntries SET min_percentage=%s WHERE scale_id=%s AND letter_grade='F'", (original_minimum,sid), True)


def test_invalid_term_is_explained(client):
    login(client)
    page = client.get("/student/completed-courses?term_id=999999")
    assert page.status_code == 200
    assert b"Select a valid academic term" in page.data


def test_academic_record_validation_locks_course_credit_hours(app):
    import pytest
    from mysql.connector.errors import DatabaseError

    # Hold the same transaction used by an academic record write, then
    # check that a second connection cannot acquire an exclusive course lock.
    with app.app_context():
        db = get_db()
        try:
            record, errors = AcademicRecordService().validate_record(
                1, 4, 3, "A", lock_policy=True
            )
            assert not errors
            assert record.earned_credits == 3
            with app.app_context():
                other_db = get_db()
                assert other_db is not db
                cursor = other_db.cursor()
                try:
                    with pytest.raises(DatabaseError) as exc:
                        cursor.execute(
                            "SELECT course_id FROM Courses WHERE course_id=%s FOR UPDATE NOWAIT",
                            (4,),
                        )
                        cursor.fetchall()
                    assert exc.value.errno == 3572
                finally:
                    cursor.close()
                    other_db.rollback()
        finally:
            db.rollback()
