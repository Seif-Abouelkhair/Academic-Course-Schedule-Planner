import re

import pytest


STUDENT_EMAIL = "mohab@example.com"
ADMIN_EMAIL = "seif@example.com"
DEMO_PASSWORD = "Planner123!"


def get_csrf_token(response):
    match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        response.get_data(as_text=True)
    )

    assert match is not None, "CSRF token not found."

    return match.group(1)


def login(client, email, password):
    response = client.get("/auth/login")

    csrf_token = get_csrf_token(response)

    return client.post(
        "/auth/login",
        data={
            "email": email,
            "password": password,
            "csrf_token": csrf_token
        },
        follow_redirects=False
    )


def logout(client, dashboard_url):
    response = client.get(dashboard_url)

    csrf_token = get_csrf_token(response)

    return client.post(
        "/auth/logout",
        data={
            "csrf_token": csrf_token
        },
        follow_redirects=False
    )


# Login page

def test_login_page(client):
    response = client.get("/auth/login")

    assert response.status_code == 200
    assert b"Login to Your Account" in response.data
    assert b"csrf_token" in response.data


# Successful login

def test_student_login_redirect(client):
    response = login(
        client,
        STUDENT_EMAIL,
        DEMO_PASSWORD
    )

    assert response.status_code == 302
    assert response.location == "/student/dashboard"


def test_admin_login_redirect(client):
    response = login(
        client,
        ADMIN_EMAIL,
        DEMO_PASSWORD
    )

    assert response.status_code == 302
    assert response.location == "/admin/dashboard"


def test_login_creates_session(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    with client.session_transaction() as session:
        assert session["user_id"] == 2
        assert session["role"] == "student"
        assert session["email"] == STUDENT_EMAIL
        assert session["full_name"] == "Mohab"


def test_session_excludes_password(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    with client.session_transaction() as session:
        assert "password" not in session
        assert "password_hash" not in session


# Invalid login

def test_invalid_password(client):
    response = login(
        client,
        STUDENT_EMAIL,
        "WrongPassword123!"
    )

    assert response.status_code == 200
    assert b"Invalid email or password." in response.data

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_unknown_email(client):
    response = login(
        client,
        "unknown@example.com",
        DEMO_PASSWORD
    )

    assert response.status_code == 200
    assert b"Invalid email or password." in response.data

    with client.session_transaction() as session:
        assert "user_id" not in session


def test_login_requires_csrf(client):
    response = client.post(
        "/auth/login",
        data={
            "email": STUDENT_EMAIL,
            "password": DEMO_PASSWORD
        }
    )

    assert response.status_code == 400

    with client.session_transaction() as session:
        assert "user_id" not in session


# Protected dashboards

@pytest.mark.parametrize(
    "dashboard_url",
    [
        "/student/dashboard",
        "/admin/dashboard"
    ]
)
def test_dashboard_requires_login(client, dashboard_url):
    response = client.get(dashboard_url)

    assert response.status_code == 302
    assert response.location == "/auth/login"


def test_student_dashboard_access(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = client.get("/student/dashboard")

    assert response.status_code == 200
    assert b"Student Dashboard" in response.data
    assert b"Welcome, Mohab" in response.data


def test_admin_dashboard_access(client):
    login(client, ADMIN_EMAIL, DEMO_PASSWORD)

    response = client.get("/admin/dashboard")

    assert response.status_code == 200
    assert b"Administrator Dashboard" in response.data
    assert b"Welcome, Seif" in response.data


def test_student_cannot_access_admin_dashboard(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = client.get("/admin/dashboard")

    assert response.status_code == 403


def test_admin_cannot_access_student_dashboard(client):
    login(client, ADMIN_EMAIL, DEMO_PASSWORD)

    response = client.get("/student/dashboard")

    assert response.status_code == 403


# Logout

def test_logout_clears_session(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = logout(client, "/student/dashboard")

    assert response.status_code == 302
    assert response.location == "/"

    with client.session_transaction() as session:
        assert "user_id" not in session
        assert "role" not in session
        assert "email" not in session
        assert "full_name" not in session


@pytest.mark.parametrize(
    "email, dashboard_url",
    [
        (STUDENT_EMAIL, "/student/dashboard"),
        (ADMIN_EMAIL, "/admin/dashboard")
    ]
)
def test_dashboard_inaccessible_after_logout(
    client,
    email,
    dashboard_url
):
    login(client, email, DEMO_PASSWORD)

    logout(client, dashboard_url)

    response = client.get(dashboard_url)

    assert response.status_code == 302
    assert response.location == "/auth/login"


def test_logout_requires_post(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = client.get("/auth/logout")

    assert response.status_code == 405

    with client.session_transaction() as session:
        assert "user_id" in session


def test_logout_requires_csrf(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = client.post("/auth/logout")

    assert response.status_code == 400

    with client.session_transaction() as session:
        assert "user_id" in session


# Home page navigation

def test_guest_home_navigation(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b'/auth/login' in response.data
    assert b'/auth/register' in response.data
    assert b'/auth/logout' not in response.data


def test_student_home_navigation(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    response = client.get("/")

    assert response.status_code == 200
    assert b'/student/dashboard' in response.data
    assert b'/auth/logout' in response.data
    assert b'/admin/dashboard' not in response.data


def test_admin_home_navigation(client):
    login(client, ADMIN_EMAIL, DEMO_PASSWORD)

    response = client.get("/")

    assert response.status_code == 200
    assert b'/admin/dashboard' in response.data
    assert b'/auth/logout' in response.data
    assert b'/student/dashboard' not in response.data


def test_logout_confirmation_message(client):
    login(client, STUDENT_EMAIL, DEMO_PASSWORD)

    logout(client, "/student/dashboard")

    response = client.get("/")

    assert response.status_code == 200

    assert (
        b"You have been logged out successfully."
        in response.data
    )