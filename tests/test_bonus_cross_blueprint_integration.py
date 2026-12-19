"""End-to-end HTTP workflows through Flask's test client and the isolated MySQL DB."""

from requirements_evolution_support import (
    ADMIN_EMAIL, EYAD_EMAIL, EYAD_PLAN_ID, MOHAB_EMAIL, MOHAB_MAIN_PLAN_ID,
    get_csrf_token, login,
)


RECORD = "/student/exports/academic-record.csv"
GPA = "/student/gpa-calculator"
REPORT = "/admin/reports?report=offerings&term_id=3"


def test_projection_export_and_logout_preserve_academic_record(app):
    client = app.test_client()
    login(client, EYAD_EMAIL)
    record_before = client.get(RECORD)
    assert record_before.status_code == 200
    assert "20240002.csv" in record_before.headers["Content-Disposition"]

    token = get_csrf_token(client.get(f"{GPA}?plan_id={EYAD_PLAN_ID}"))
    result = client.post(GPA, data={
        "plan_id": str(EYAD_PLAN_ID), "grade_4": "A", "csrf_token": token
    })
    assert result.status_code == 200
    assert b'id="projected-cgpa"' in result.data
    record_after = client.get(RECORD)
    assert record_after.status_code == 200
    assert record_after.data == record_before.data

    assert client.post("/auth/logout", data={"csrf_token": token}).status_code == 302
    for url in (RECORD, GPA):
        response = client.get(url)
        assert response.status_code == 302
        assert "/auth/login" in response.location


def test_role_switch_does_not_retain_admin_access(app):
    client = app.test_client()
    login(client, ADMIN_EMAIL)
    assert client.get(REPORT).status_code == 200
    assert client.get(RECORD).status_code == 403
    assert client.get(GPA).status_code == 403
    # A fresh login on the same browser must replace the administrator session.
    login(client, EYAD_EMAIL)
    assert client.get(REPORT).status_code == 403
    record = client.get(RECORD)
    assert record.status_code == 200
    assert "20240002.csv" in record.headers["Content-Disposition"]


def test_independent_sessions_enforce_plan_ownership(app):
    eyad, mohab = app.test_client(), app.test_client()
    login(eyad, EYAD_EMAIL)
    login(mohab, MOHAB_EMAIL)

    def calendar(plan_id):
        return f"/student/exports/semester-plans/{plan_id}/calendar.ics"

    assert eyad.get(calendar(EYAD_PLAN_ID)).status_code == 200
    assert mohab.get(calendar(MOHAB_MAIN_PLAN_ID)).status_code == 200
    assert eyad.get(calendar(MOHAB_MAIN_PLAN_ID)).status_code == 404
    assert mohab.get(calendar(EYAD_PLAN_ID)).status_code == 404

    foreign_token = get_csrf_token(eyad.get(f"{GPA}?plan_id={EYAD_PLAN_ID}"))
    response = mohab.post(GPA, data={
        "plan_id": str(MOHAB_MAIN_PLAN_ID), "csrf_token": foreign_token
    })
    assert response.status_code == 400
