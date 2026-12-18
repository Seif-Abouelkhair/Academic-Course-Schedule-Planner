import re
from uuid import uuid4

from src.app.database import get_db

BASE = "/admin/sections"


def csrf(response):
    return re.search(rb'name="csrf_token"\s+value="([^"]+)"', response.data).group(1).decode()


def login(client, email):
    token = csrf(client.get("/auth/login"))
    assert client.post("/auth/login", data={
        "email": email, "password": "Planner123!", "csrf_token": token,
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


def test_section_creation_update_and_student_visibility(app, client):
    login(client, "seif@example.com")
    relation = query(app, "SELECT s.course_id,s.term_id FROM Sections s "
                          "JOIN Courses c ON c.course_id=s.course_id "
                          "WHERE c.is_active=1 LIMIT 1")
    number = "P5" + uuid4().hex[:12]
    data = {**relation, "section_number": number, "instructor": "Temp instructor",
            "capacity": "0", "available_seats": "0", "delivery_mode": "online", "is_active": "1"}
    token = csrf(client.get(BASE + "/new"))
    section_id = None
    try:
        assert client.post(BASE + "/new", data={**data, "csrf_token": token,
            "day_of_week": "Sunday", "start_time": "09:00", "end_time": "10:00",
            "location": "Online"}).status_code == 302
        section = query(app, "SELECT * FROM Sections WHERE section_number=%s", (number,))
        section_id = section["section_id"]
        assert section["capacity"] == 0
        assert section["delivery_mode"] == "online"
        assert query(app, "SELECT location FROM MeetingTimes WHERE section_id=%s",
                     (section_id,))["location"] == "Online"
        assert client.post(BASE + "/new", data={**data, "csrf_token": token}).status_code == 400
        edit = f"{BASE}/{section_id}/edit"
        assert client.post(edit, data={**data, "capacity": "25", "available_seats": "25",
            "csrf_token": token, "day_of_week": "Monday", "start_time": "11:00",
            "end_time": "12:00", "location": "Room 2"}).status_code == 302
        assert query(app, "SELECT day_of_week FROM MeetingTimes WHERE section_id=%s",
                     (section_id,))["day_of_week"] == "Monday"
        login(client, "mohab@example.com")
        details = f"/courses/{relation['course_id']}?term_id={relation['term_id']}"
        assert number.encode() in client.get(details).data
        login(client, "seif@example.com")
        token = csrf(client.get(edit))
        assert client.post(edit, data={**data, "capacity": "25", "available_seats": "25",
            "is_active": "0", "csrf_token": token}).status_code == 302
        login(client, "mohab@example.com")
        assert number.encode() not in client.get(details).data
    finally:
        if section_id:
            query(app, "DELETE FROM MeetingTimes WHERE section_id=%s", (section_id,), True)
        query(app, "DELETE FROM Sections WHERE section_number=%s", (number,), True)


def test_section_management_requires_admin_and_csrf(client):
    assert client.get(BASE).status_code == 302
    login(client, "mohab@example.com")
    assert client.get(BASE).status_code == 403
    login(client, "seif@example.com")
    assert client.get(BASE).status_code == 200
    assert client.post(BASE + "/new", data={}).status_code == 400
