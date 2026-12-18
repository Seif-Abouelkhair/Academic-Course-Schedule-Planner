import re
from uuid import uuid4

from src.app.database import get_db


BASE = "/admin/courses"


def csrf(response):
    return re.search(rb'name="csrf_token"\s+value="([^"]+)"', response.data).group(1).decode()


def login(client, email):
    response = client.get("/auth/login")
    assert client.post("/auth/login", data={
        "email": email, "password": "Planner123!", "csrf_token": csrf(response),
    }).status_code == 302


def query(app, sql, params=(), write=False):
    with app.app_context():
        db = get_db()
        cursor = db.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            if write:
                db.commit()
            else:
                return cursor.fetchone()
        finally:
            cursor.close()


def test_admin_course_crud_and_visibility(app, client):
    login(client, "seif@example.com")
    code = "P5" + uuid4().hex[:12].upper()
    data = {"course_code": code, "course_title": "Temp course",
            "department": "Test", "credit_hours": "3", "description": "Test"}
    try:
        token = csrf(client.get(BASE + "/new"))
        assert client.post(BASE + "/new", data={**data, "csrf_token": token}).status_code == 302
        course = query(app, "SELECT * FROM Courses WHERE course_code=%s", (code,))
        assert course["credit_hours"] == 3
        cid = course["course_id"]
        edit = f"{BASE}/{cid}/edit"
        assert code.encode() in client.get(BASE + "?q=" + code).data
        assert client.post(BASE + "/new", data={**data, "csrf_token": token}).status_code == 400
        assert client.post(edit, data={**data, "course_title": "Updated",
                                      "csrf_token": token}).status_code == 302
        assert query(app, "SELECT course_title FROM Courses WHERE course_id=%s",
                     (cid,))["course_title"] == "Updated"
        status = f"{BASE}/{cid}/status"
        client.post(status, data={"action": "deactivate", "csrf_token": token})
        assert query(app, "SELECT is_active FROM Courses WHERE course_id=%s", (cid,))["is_active"]
        client.post(status, data={"action": "deactivate", "confirm": "yes", "csrf_token": token})
        assert not query(app, "SELECT is_active FROM Courses WHERE course_id=%s", (cid,))["is_active"]
        assert b"Inactive" in client.get(BASE + "?q=" + code).data
        login(client, "mohab@example.com")
        assert b"No matching courses found" in client.get("/courses/?q=" + code).data
        login(client, "seif@example.com")
        token = csrf(client.get(edit))
        client.post(status, data={"action": "activate", "csrf_token": token})
        assert query(app, "SELECT is_active FROM Courses WHERE course_id=%s", (cid,))["is_active"]
        delete = f"{BASE}/{cid}/delete"
        client.post(delete, data={"csrf_token": token})
        assert query(app, "SELECT course_id FROM Courses WHERE course_id=%s", (cid,))
        assert client.post(delete, data={"csrf_token": token, "confirm": "yes"}).status_code == 302
        assert query(app, "SELECT course_id FROM Courses WHERE course_id=%s", (cid,)) is None
    finally:
        query(app, "DELETE FROM Courses WHERE course_code=%s", (code,), write=True)


def test_admin_cannot_delete_referenced_course(app, client):
    login(client, "seif@example.com")
    course = query(app, "SELECT course_id FROM CompletedCourses LIMIT 1")
    cid = course["course_id"]
    token = csrf(client.get(f"{BASE}/{cid}/edit"))
    response = client.post(f"{BASE}/{cid}/delete",
                           data={"csrf_token": token, "confirm": "yes"},
                           follow_redirects=True)
    assert b"Deactivate it instead" in response.data
    assert query(app, "SELECT course_id FROM Courses WHERE course_id=%s", (cid,))


def test_admin_courses_role_and_csrf(client):
    assert client.get(BASE).status_code == 302
    login(client, "mohab@example.com")
    assert client.get(BASE).status_code == 403
    token = csrf(client.get("/student/dashboard"))
    assert client.post(BASE + "/new", data={"csrf_token": token}).status_code == 403
    login(client, "seif@example.com")
    assert client.get(BASE).status_code == 200
    assert client.post(BASE + "/new", data={}).status_code == 400
    assert client.get(BASE + "/1/delete").status_code == 405
