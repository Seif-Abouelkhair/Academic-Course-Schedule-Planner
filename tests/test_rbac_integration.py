import re

from flask import jsonify

from src.app.repositories.repository_factory import (
    RepositoryFactory
)

from src.app.utils.auth_decorators import (
    role_required,
    get_current_student_id,
    require_student_ownership
)


# Authentication helper

def login(client, email, password="Planner123!"):

    response = client.get("/auth/login")

    match = re.search(
        r'name="csrf_token"\s+value="([^"]+)"',
        response.get_data(as_text=True)
    )

    assert match is not None

    response = client.post(
        "/auth/login",
        data={
            "email": email,
            "password": password,
            "csrf_token": match.group(1)
        },
        follow_redirects=False
    )

    assert response.status_code == 302

    with client.session_transaction() as session:
        assert "user_id" in session

    return response


# Test-only routes for ownership verification

def register_ownership_test_routes(app):

    @app.route("/test/student/identity")
    @role_required("student")
    def student_identity():

        return jsonify({
            "student_id": get_current_student_id()
        })

    @app.route("/test/student/records/<int:student_id>")
    @role_required("student")
    def student_records(student_id):

        require_student_ownership(student_id)

        return jsonify({
            "student_id": student_id,
            "authorized": True
        })


# Test 1: Student identity is retrieved from MySQL

def test_student_identity_lookup(app):

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_email(
            "mohab@example.com"
        )

        assert user is not None

        student = repository.find_student_by_user_id(
            user["user_id"]
        )

        assert student is not None
        assert student["user_id"] == user["user_id"]
        assert student["student_number"] == "20240001"


# Test 2: Administrator identity is retrieved from MySQL

def test_admin_identity_lookup(app):

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_email(
            "seif@example.com"
        )

        assert user is not None

        admin = repository.find_admin_by_user_id(
            user["user_id"]
        )

        assert admin is not None
        assert admin["user_id"] == user["user_id"]


# Test 3: Student cannot be retrieved as administrator

def test_student_is_not_admin(app):

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_email(
            "mohab@example.com"
        )

        assert repository.find_admin_by_user_id(
            user["user_id"]
        ) is None


# Test 4: Administrator cannot be retrieved as student

def test_admin_is_not_student(app):

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_email(
            "seif@example.com"
        )

        assert repository.find_student_by_user_id(
            user["user_id"]
        ) is None


# Test 5: Nonexistent identities are rejected

def test_nonexistent_identity(app):

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        assert repository.find_student_by_user_id(-1) is None
        assert repository.find_admin_by_user_id(-1) is None


# Test 6: Student receives custom 403 page

def test_student_custom_403_page(client):

    login(client, "mohab@example.com")

    response = client.get("/admin/dashboard")

    assert response.status_code == 403
    assert b"Access Denied" in response.data
    assert b"Return to Student Dashboard" in response.data


# Test 7: Administrator receives custom 403 page

def test_admin_custom_403_page(client):

    login(client, "seif@example.com")

    response = client.get("/student/dashboard")

    assert response.status_code == 403
    assert b"Access Denied" in response.data

    assert (
        b"Return to Administrator Dashboard"
        in response.data
    )


# Test 8: Student cannot gain administrator permissions
# through incorrect session role information

def test_student_session_role_override(client):

    login(client, "mohab@example.com")

    with client.session_transaction() as session:
        session["role"] = "admin"

    response = client.get("/admin/dashboard")

    assert response.status_code == 403

    with client.session_transaction() as session:
        assert session["role"] == "student"


# Test 9: Administrator role is refreshed from MySQL

def test_admin_session_role_override(client):

    login(client, "seif@example.com")

    with client.session_transaction() as session:
        session["role"] = "student"

    response = client.get("/student/dashboard")

    assert response.status_code == 403

    with client.session_transaction() as session:
        assert session["role"] == "admin"


# Test 10: Invalid session user is rejected

def test_invalid_session_user(client):

    with client.session_transaction() as session:

        session["user_id"] = -1
        session["role"] = "admin"

    response = client.get("/admin/dashboard")

    assert response.status_code == 302
    assert "/auth/login" in response.location

    with client.session_transaction() as session:
        assert "user_id" not in session
        assert "role" not in session


# Test 11: Authenticated student identity

def test_authenticated_student_identity(app, client):

    register_ownership_test_routes(app)

    login(client, "mohab@example.com")

    response = client.get("/test/student/identity")

    assert response.status_code == 200

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_email(
            "mohab@example.com"
        )

        student = repository.find_student_by_user_id(
            user["user_id"]
        )

    assert response.get_json()["student_id"] == student["student_id"]


# Test 12: Student can access their own records

def test_student_own_records(app, client):

    register_ownership_test_routes(app)

    login(client, "mohab@example.com")

    identity = client.get("/test/student/identity")

    assert identity.status_code == 200

    student_id = identity.get_json()["student_id"]

    response = client.get(
        f"/test/student/records/{student_id}"
    )

    assert response.status_code == 200
    assert response.get_json()["authorized"] is True


# Test 13: Student cannot access another student's records

def test_other_student_records_denied(app, client):

    register_ownership_test_routes(app)

    login(client, "mohab@example.com")

    with app.app_context():

        repository = RepositoryFactory.create_user_repository()

        other_user = repository.find_by_email(
            "eyad@example.com"
        )

        other_student = repository.find_student_by_user_id(
            other_user["user_id"]
        )

        other_student_id = other_student["student_id"]

    response = client.get(
        f"/test/student/records/{other_student_id}"
    )

    assert response.status_code == 403
    assert b"Access Denied" in response.data


# Test 14: Administrator cannot access student-only records

def test_admin_student_records_denied(app, client):

    register_ownership_test_routes(app)

    login(client, "seif@example.com")

    response = client.get("/test/student/records/1")

    assert response.status_code == 403


# Test 15: Guest cannot access student records

def test_guest_student_records_denied(app, client):

    register_ownership_test_routes(app)

    response = client.get("/test/student/records/1")

    assert response.status_code == 302
    assert "/auth/login" in response.location


# Test 16: Student dashboard cache protection

def test_student_dashboard_cache_headers(client):

    login(client, "mohab@example.com")

    response = client.get("/student/dashboard")

    assert response.status_code == 200
    assert "no-store" in response.headers["Cache-Control"]
    assert "private" in response.headers["Cache-Control"]
    assert response.headers["Pragma"] == "no-cache"
    assert response.headers["Expires"] == "0"


# Test 17: Administrator dashboard cache protection

def test_admin_dashboard_cache_headers(client):

    login(client, "seif@example.com")

    response = client.get("/admin/dashboard")

    assert response.status_code == 200
    assert "no-store" in response.headers["Cache-Control"]
    assert "private" in response.headers["Cache-Control"]


# Test 18: Forbidden responses are not cached

def test_forbidden_cache_headers(client):

    login(client, "mohab@example.com")

    response = client.get("/admin/dashboard")

    assert response.status_code == 403
    assert "no-store" in response.headers["Cache-Control"]


# Test 19: Login page cache protection

def test_login_page_cache_headers(client):

    response = client.get("/auth/login")

    assert response.status_code == 200
    assert "no-store" in response.headers["Cache-Control"]


# Test 20: Static files retain normal caching behavior

def test_static_file_cache_policy(client):

    response = client.get("/static/css/style.css")

    assert response.status_code == 200

    cache_control = response.headers.get(
        "Cache-Control", ""
    )

    assert "no-store" not in cache_control