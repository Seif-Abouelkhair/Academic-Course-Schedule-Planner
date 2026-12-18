import re
from uuid import uuid4

import pytest
from werkzeug.datastructures import MultiDict

from src.app.database import get_db
from src.app.repositories.audit_repository import AuditRepository
from src.app.repositories.course_repository import CourseRepository
from src.app.services.admin_prerequisite_service import AdminPrerequisiteService


def token(response):
    return re.search(rb'name="csrf_token"\s+value="([^"]+)"', response.data).group(1).decode()


def login(client, email="seif@example.com"):
    csrf = token(client.get("/auth/login"))
    assert client.post("/auth/login", data={"email": email, "password": "Planner123!",
                                           "csrf_token": csrf}).status_code == 302


def sql(app, statement, params=(), write=False):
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


@pytest.fixture
def course_pair(app):
    ids = []
    try:
        for _ in range(2):
            ids.append(sql(app, """INSERT INTO Courses (course_code,course_title,department,credit_hours)
                                  VALUES (%s,'Temporary test course','Test',3)""",
                           ("P5" + uuid4().hex[:12],), True))
        yield ids
    finally:
        if len(ids) == 2:
            a, b = ids
            for key in (f"{a}:{b}", f"{b}:{a}"):
                sql(app, "DELETE FROM AcademicRuleAudit WHERE entity_type='prerequisite' AND entity_key=%s",
                    (key,), True)
            sql(app, "DELETE FROM Prerequisites WHERE course_id IN (%s,%s)", (a,b), True)
        for cid in ids:
            sql(app, "DELETE FROM Courses WHERE course_id=%s", (cid,), True)


def test_prerequisite_audited_and_deactivated(app, client, course_pair):
    login(client)
    a,b = course_pair
    base = "/admin/prerequisites"
    csrf = token(client.get(base))
    form = {"course_id": a, "prerequisite_id": b, "minimum_grade": "D", "csrf_token": csrf}
    assert client.post(base, data=form).status_code == 302
    assert sql(app, "SELECT is_active FROM Prerequisites WHERE course_id=%s AND prerequisite_course_id=%s",
               (a,b))[0]["is_active"] == 1
    response = client.post(base, data={**form, "course_id": b, "prerequisite_id": a}, follow_redirects=True)
    assert b"Circular prerequisite" in response.data
    assert not sql(app, "SELECT * FROM Prerequisites WHERE course_id=%s AND prerequisite_course_id=%s",
                   (b,a))
    assert client.post(f"{base}/{a}/{b}", data={"minimum_grade": "D", "is_active": "0",
                                              "csrf_token": csrf}).status_code == 302
    with app.app_context():
        assert CourseRepository().get_prerequisites(a) == []
    audit = sql(app, """SELECT operation,admin_id,changed_at FROM AcademicRuleAudit
                        WHERE entity_type='prerequisite' AND entity_key=%s ORDER BY audit_id""",
                (f"{a}:{b}",))
    assert [row["operation"] for row in audit] == ["create", "deactivate"]
    assert all(row["admin_id"] and row["changed_at"] for row in audit)


def test_grade_scale_create_and_activate(app, client):
    login(client)
    original = sql(app, "SELECT scale_id FROM GradeScales WHERE is_active=TRUE")[0]["scale_id"]
    entries = sql(app, "SELECT * FROM GradeScaleEntries WHERE scale_id=%s", (original,))
    name = "Temporary " + uuid4().hex
    base = "/admin/grading-rules"
    csrf = token(client.get(base + "/new"))
    fields = [("scale_name", name), ("description", "Test"),
              ("repeat_policy", "best_attempt"), ("csrf_token", csrf)]
    for entry in entries:
        for key in ("letter_grade","grade_points","min_percentage","max_percentage","include_in_gpa","earns_credit"):
            fields.append((key, str(entry[key])))
    try:
        assert client.post(base + "/new", data=MultiDict(fields)).status_code == 302
        scale = sql(app, "SELECT * FROM GradeScales WHERE scale_name=%s", (name,))[0]
        sid = scale["scale_id"]
        assert not scale["is_active"]
        assert scale["repeat_policy"] == "best_attempt"
        client.post(f"{base}/{sid}/activate", data={"confirm": "yes", "csrf_token": csrf})
        active = sql(app, "SELECT scale_id FROM GradeScales WHERE is_active=TRUE")
        assert active == [{"scale_id": sid}]
        audit = sql(app, """SELECT operation FROM AcademicRuleAudit WHERE entity_type='grade_scale'
                            AND entity_key=%s ORDER BY audit_id""", (str(sid),))
        assert [row["operation"] for row in audit] == ["create", "activate"]
    finally:
        sql(app, "UPDATE GradeScales SET is_active=(scale_id=%s)", (original,), True)
        for row in sql(app, "SELECT scale_id FROM GradeScales WHERE scale_name=%s", (name,)):
            sid = row["scale_id"]
            sql(app, "DELETE FROM AcademicRuleAudit WHERE entity_type='grade_scale' AND entity_key=%s", (str(sid),), True)
            sql(app, "DELETE FROM GradeScaleEntries WHERE scale_id=%s", (sid,), True)
            sql(app, "DELETE FROM GradeScales WHERE scale_id=%s", (sid,), True)


def test_rules_are_admin_only_and_require_csrf(client):
    paths = ("/admin/prerequisites", "/admin/grading-rules", "/admin/academic-rule-audit")
    for path in paths:
        assert client.get(path).status_code == 302
    login(client, "mohab@example.com")
    for path in paths:
        assert client.get(path).status_code == 403
    login(client)
    for path in paths:
        assert client.get(path).status_code == 200
    assert client.post("/admin/prerequisites", data={}).status_code == 400
    assert client.post("/admin/grading-rules/new", data={}).status_code == 400


def test_audit_failure_rolls_back_prerequisite(app, course_pair, monkeypatch):
    a,b = course_pair
    admin = sql(app, "SELECT admin_id FROM Administrators LIMIT 1")[0]["admin_id"]
    def fail(*args, **kwargs):
        raise RuntimeError("audit write failed")
    monkeypatch.setattr(AuditRepository, "record", fail)
    with app.app_context(), pytest.raises(RuntimeError, match="audit write failed"):
        AdminPrerequisiteService().save(admin, a, b, "D", "1", True)
    assert not sql(app, "SELECT * FROM Prerequisites WHERE course_id=%s AND prerequisite_course_id=%s", (a,b))
