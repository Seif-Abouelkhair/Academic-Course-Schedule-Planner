from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from mysql.connector import IntegrityError

from src.app.services.admin_section_service import AdminSectionService, SectionAdminError

FORM = {"course_id": "1", "term_id": "2", "section_number": "A1",
        "instructor": "Teacher", "capacity": "20", "available_seats": "10",
        "is_active": "1", "delivery_mode": "online"}
MEETING = {"day_of_week": "Sunday", "start_time": "09:00", "end_time": "10:00",
           "location": "Room"}


@pytest.fixture
def service():
    repo = Mock()
    @contextmanager
    def transaction():
        yield
    repo.transaction.side_effect = transaction
    repo.lock_course_and_term.return_value = True
    repo.lock_section.return_value = {"course_id": 1, "term_id": 2, "capacity": 20,
                                      "available_seats": 10}
    repo.has_planned_reference.return_value = False
    return AdminSectionService(repo)


@pytest.mark.parametrize("field,value", [
    ("course_id", "0"), ("term_id", "invalid"), ("section_number", ""),
    ("section_number", "x"*21), ("capacity", "-1"), ("capacity", "3.5"),
    ("available_seats", "21"), ("available_seats", "-1"), ("delivery_mode", "bad"),
    ("is_active", "bad"), ("instructor", "x"*101),
])
def test_invalid_sections_are_not_written(service, field, value):
    with pytest.raises(SectionAdminError):
        service.save({**FORM, field: value}, [])
    service.repository.create_section.assert_not_called()


def test_zero_capacity_and_unknown_seats(service):
    data = {**FORM, "capacity": "0", "available_seats": ""}
    section = service.validate_section(data)
    assert section.capacity == 0
    assert section.available_seats is None


@pytest.mark.parametrize("change", [
    {"day_of_week": "Someday"}, {"start_time": "24:00"}, {"end_time": "08:00"},
    {"start_time": ""}, {"location": "x"*101},
])
def test_invalid_meeting_is_rejected(service, change):
    with pytest.raises(SectionAdminError):
        service.save(FORM, [{**MEETING, **change}])
    service.repository.create_section.assert_not_called()


def test_overlapping_meetings_are_rejected(service):
    with pytest.raises(SectionAdminError, match="overlap"):
        service.save(FORM, [MEETING, {**MEETING, "start_time": "09:30", "end_time": "11:00"}])


def test_create_section_with_meeting(service):
    service.repository.create_section.return_value = 8
    assert service.save(FORM, [MEETING]) == 8
    args = service.repository.replace_meetings.call_args.args
    assert args[0] == 8
    assert args[1][0].start_minutes == 540


def test_unknown_course_or_term_rejected(service):
    service.repository.lock_course_and_term.return_value = False
    with pytest.raises(SectionAdminError, match="does not exist"):
        service.save(FORM, [])


def test_duplicate_section_rejected(service):
    service.repository.create_section.side_effect = IntegrityError(errno=1062)
    with pytest.raises(SectionAdminError, match="already exists"):
        service.save(FORM, [])


def test_saved_plan_prevents_reassignment(service):
    service.repository.has_planned_reference.return_value = True
    with pytest.raises(SectionAdminError, match="saved plans"):
        service.save({**FORM, "term_id": "3"}, [], 9)
    service.repository.update_section.assert_not_called()


def test_capacity_cannot_fall_below_recorded_unavailable_seats(service):
    with pytest.raises(SectionAdminError, match="previously reported"):
        service.save({**FORM, "capacity": "5", "available_seats": "0"}, [], 9)
    service.repository.update_section.assert_not_called()


def test_update_without_meetings_marks_schedule_unknown(service):
    service.save(FORM, [], 9)
    service.repository.update_section.assert_called_once()
    service.repository.replace_meetings.assert_called_once_with(9, [])
