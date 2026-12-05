import re

from unittest.mock import Mock

from src.app.services.prerequisite_service import (
    PrerequisiteService
)


def login(client, email="mohab@example.com"):

    response = client.get("/auth/login")

    token = re.search(
        rb'name="csrf_token"\s+value="([^"]+)"',
        response.data
    ).group(1).decode()

    return client.post(
        "/auth/login",
        data={
            "email": email,
            "password": "Planner123!",
            "csrf_token": token
        },
        follow_redirects=False
    )


# FR-04: Browse Course Catalog

def test_guest_cannot_access_catalog(client):

    response = client.get("/courses/")

    assert response.status_code == 302


def test_student_catalog(client):

    assert login(client).status_code == 302

    response = client.get("/courses/")

    assert response.status_code == 200
    assert b"Course Catalog" in response.data


def test_admin_catalog(client):

    assert login(
        client, "seif@example.com"
    ).status_code == 302

    response = client.get("/courses/")

    assert response.status_code == 200


def test_catalog_pagination(client):

    login(client)

    response = client.get("/courses/?page=2")

    assert response.status_code == 200
    assert b"Page 2 of 2" in response.data


# FR-05: Search and Filter Courses

def test_search_by_code(client):

    login(client)

    response = client.get("/courses/?q=CSAI203")

    assert response.status_code == 200
    assert b"CSAI203" in response.data


def test_search_no_results(client):

    login(client)

    response = client.get(
        "/courses/?q=NONEXISTENT999"
    )

    assert response.status_code == 200
    assert b"No matching courses found" in response.data


def test_credit_filter(client):

    login(client)

    response = client.get(
        "/courses/?min_credits=10"
    )

    assert response.status_code == 200
    assert b"No matching courses found" in response.data


def test_invalid_credit_range(client):

    login(client)

    response = client.get(
        "/courses/?min_credits=5&max_credits=2"
    )

    assert response.status_code == 200
    assert b"Minimum credits cannot exceed" in response.data


def test_invalid_term(client):

    login(client)

    response = client.get(
        "/courses/?term_id=99999"
    )

    assert response.status_code == 200
    assert b"Invalid academic term" in response.data


def test_combined_filters(client):

    login(client)

    response = client.get(
        "/courses/?q=CSAI203"
        "&min_credits=3&max_credits=3&term_id=3"
    )

    assert response.status_code == 200
    assert b"1</strong> matching course" in response.data


# FR-06: Course Details

def test_course_details(client):

    login(client)

    response = client.get("/courses/4?term_id=3")

    assert response.status_code == 200
    assert b"CSAI203" in response.data
    assert b"Prerequisites" in response.data
    assert b"Course Sections" in response.data
    assert b"Remaining Seats" in response.data


def test_nonexistent_course(client):

    login(client)

    response = client.get("/courses/99999")

    assert response.status_code == 404


def test_guest_cannot_access_details(client):

    response = client.get("/courses/4")

    assert response.status_code == 302


def test_details_invalid_term(client):

    login(client)

    response = client.get(
        "/courses/4?term_id=99999"
    )

    assert response.status_code == 200
    assert b"Invalid academic term" in response.data


# FR-07: Prerequisite Eligibility

def make_service(records, minimum_grade="C"):

    course_repository = Mock()
    completed_repository = Mock()

    course_repository.find_course_by_id.return_value = {
        "course_id": 4,
        "is_active": True
    }

    course_repository.get_prerequisites.return_value = [
        {
            "prerequisite_course_id": 3,
            "course_code": "CSAI201",
            "course_title": "Data Structures",
            "minimum_grade": minimum_grade
        }
    ]

    completed_repository.find_by_student_id.return_value = records

    completed_repository.get_active_grade_scales.return_value = [
        {"scale_id": 1}
    ]

    completed_repository.get_grade_entries.return_value = [
        {"letter_grade": "A", "grade_points": 4.0},
        {"letter_grade": "B", "grade_points": 3.0},
        {"letter_grade": "C", "grade_points": 2.0},
        {"letter_grade": "D", "grade_points": 1.0},
        {"letter_grade": "F", "grade_points": 0.0}
    ]

    return PrerequisiteService(
        course_repository,
        completed_repository
    )


def record(grade, credits=3):

    return {
        "course_id": 3,
        "grade": grade,
        "earned_credits": credits,
        "credit_hours": 3
    }


def test_prerequisite_satisfied():

    service = make_service([record("A")])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is True
    assert result["status"] == "eligible"
    assert len(result["satisfied"]) == 1


def test_minimum_grade_not_satisfied():

    service = make_service([record("D")])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False
    assert result["status"] == "ineligible"


def test_failed_prerequisite():

    service = make_service([record("F", 0)])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False
    assert len(result["unsatisfied"]) == 1


def test_missing_academic_record():

    service = make_service([])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False
    assert result["status"] == "unverified"


def test_unknown_grade():

    service = make_service([record("UNKNOWN")])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False
    assert result["status"] == "unverified"


def test_repeated_prerequisite_attempts():

    service = make_service([
        record("F", 0),
        record("A")
    ])

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is True


def test_no_prerequisites():

    service = make_service([])

    service.course_repository.get_prerequisites.return_value = []

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is True


def test_missing_grading_scale():

    service = make_service([record("A")])

    service.completed_course_repository.get_active_grade_scales.return_value = []

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False
    assert result["status"] == "unverified"


def test_inactive_course():

    service = make_service([record("A")])

    service.course_repository.find_course_by_id.return_value = {
        "course_id": 4,
        "is_active": False
    }

    result = service.check_eligibility(1, 4)

    assert result["eligible"] is False


def test_eligibility_display(client):

    login(client)

    response = client.get("/courses/4")

    assert response.status_code == 200
    assert b"Prerequisite Eligibility" in response.data