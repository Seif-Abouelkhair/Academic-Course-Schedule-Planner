from src.app.models.completed_course import CompletedCourse


def test_create_completed_course():

    record = CompletedCourse(
        student_id=1,
        course_id=4,
        term_id=3,
        grade="A",
        earned_credits=3
    )

    assert record.student_id == 1
    assert record.course_id == 4
    assert record.term_id == 3
    assert record.grade == "A"
    assert record.earned_credits == 3
    assert record.completed_course_id is None


def test_completed_course_with_id():

    record = CompletedCourse(
        student_id=1,
        course_id=4,
        term_id=3,
        grade="A",
        earned_credits=3,
        completed_course_id=12
    )

    assert record.completed_course_id == 12


def test_completed_course_to_dict():

    record = CompletedCourse(
        student_id=1,
        course_id=4,
        term_id=3,
        grade="A",
        earned_credits=3,
        completed_course_id=12
    )

    assert record.to_dict() == {
        "completed_course_id": 12,
        "student_id": 1,
        "course_id": 4,
        "term_id": 3,
        "grade": "A",
        "earned_credits": 3
    }


def test_completed_course_from_dict():

    data = {
        "completed_course_id": 12,
        "student_id": 1,
        "course_id": 4,
        "term_id": 3,
        "grade": "B",
        "earned_credits": 3
    }

    record = CompletedCourse.from_dict(data)

    assert record.completed_course_id == 12
    assert record.student_id == 1
    assert record.course_id == 4
    assert record.term_id == 3
    assert record.grade == "B"
    assert record.earned_credits == 3


def test_completed_course_from_dict_without_id():

    data = {
        "student_id": 1,
        "course_id": 4,
        "term_id": 3,
        "grade": "A",
        "earned_credits": 3
    }

    record = CompletedCourse.from_dict(data)

    assert record.completed_course_id is None


def test_completed_course_round_trip():

    original = CompletedCourse(
        student_id=1,
        course_id=4,
        term_id=3,
        grade="A",
        earned_credits=3
    )

    restored = CompletedCourse.from_dict(
        original.to_dict()
    )

    assert restored == original


def test_failed_course_record():

    record = CompletedCourse(
        student_id=1,
        course_id=4,
        term_id=3,
        grade="F",
        earned_credits=0
    )

    assert record.grade == "F"
    assert record.earned_credits == 0