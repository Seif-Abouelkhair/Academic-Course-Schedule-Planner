import re

from mysql.connector import Error

from ..models.meeting_time import MeetingTime, WEEK_DAYS
from ..models.section_offering import SectionOffering
from ..repositories.repository_factory import RepositoryFactory


class SectionAdminError(ValueError):
    pass


class SectionNotFound(SectionAdminError):
    pass


class AdminSectionService:
    MODES = ("in_person", "online", "hybrid")

    def __init__(self, repository=None):
        self.repository = repository or RepositoryFactory.create_section_repository()

    @staticmethod
    def integer(value, label, minimum=0, optional=False):
        text = str(value if value is not None else "").strip()
        if not text and optional:
            return None
        if not re.fullmatch(r"[0-9]{1,10}", text) or not minimum <= int(text) <= 2147483647:
            raise SectionAdminError(f"{label} must be a whole number of at least {minimum}.")
        return int(text)

    def options(self):
        return {"courses": self.repository.course_options(),
                "terms": self.repository.term_options(), "days": WEEK_DAYS, "modes": self.MODES}

    def list_sections(self, term):
        term_id = self.integer(term, "Term", 1, optional=True)
        return self.repository.list_admin_sections(term_id)

    def get_section(self, section_id):
        section = self.repository.get_admin_section(section_id)
        if section is None:
            raise SectionNotFound("Section not found.")
        meetings = [MeetingTime.from_dict(m).to_dict()
                    for m in self.repository.get_meeting_times([section_id])]
        return section, meetings

    @classmethod
    def validate_section(cls, form):
        course = cls.integer(form.get("course_id"), "Course", 1)
        term = cls.integer(form.get("term_id"), "Term", 1)
        number = str(form.get("section_number") or "").strip()
        instructor = str(form.get("instructor") or "").strip()
        if not number or len(number) > 20:
            raise SectionAdminError("Section number is required (maximum 20 characters).")
        if len(instructor) > 100:
            raise SectionAdminError("Instructor cannot exceed 100 characters.")
        capacity = cls.integer(form.get("capacity"), "Capacity")
        seats = cls.integer(form.get("available_seats"), "Available seats", optional=True)
        if seats is not None and seats > capacity:
            raise SectionAdminError("Available seats cannot exceed capacity.")
        mode = form.get("delivery_mode") or None
        if mode is not None and mode not in cls.MODES:
            raise SectionAdminError("Invalid delivery mode.")
        status = form.get("is_active")
        if status not in ("1", "0"):
            raise SectionAdminError("Invalid section status.")
        return SectionOffering(course, term, number, instructor or None,
                               capacity, seats, status == "1", mode)

    @staticmethod
    def validate_meetings(rows):
        meetings = []
        for row in rows:
            day, start, end, location = (
                str(row.get(key) or "").strip()
                for key in ("day_of_week", "start_time", "end_time", "location")
            )
            if not any((day, start, end, location)):
                continue
            if day not in WEEK_DAYS or not all(
                re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", t) for t in (start, end)
            ):
                raise SectionAdminError("Each meeting needs a valid day and start/end time.")
            if len(location) > 100:
                raise SectionAdminError("Meeting location cannot exceed 100 characters.")
            meeting = MeetingTime.from_dict({"day_of_week": day, "start_time": start,
                                              "end_time": end, "location": location or None})
            if not meeting.is_complete:
                raise SectionAdminError("Meeting end time must be after start time.")
            if any(m.day_of_week == day and meeting.start_minutes < m.end_minutes
                   and m.start_minutes < meeting.end_minutes for m in meetings):
                raise SectionAdminError("Meetings for one section cannot overlap.")
            meetings.append(meeting)
        return meetings

    def save(self, form, rows, section_id=None):
        section = self.validate_section(form)
        meetings = self.validate_meetings(rows)
        try:
            with self.repository.transaction():
                if not self.repository.lock_course_and_term(section.course_id, section.term_id):
                    raise SectionAdminError("The selected course or academic term does not exist.")
                if section_id is None:
                    section_id = self.repository.create_section(section)
                else:
                    current = self.repository.lock_section(section_id)
                    if current is None:
                        raise SectionNotFound("Section not found.")
                    if (current["course_id"], current["term_id"]) != (section.course_id, section.term_id):
                        if self.repository.has_planned_reference(section_id):
                            raise SectionAdminError(
                                "Course or term cannot change while this section is in saved plans."
                            )
                    if current["available_seats"] is not None:
                        unavailable = current["capacity"] - current["available_seats"]
                        if section.capacity < current["capacity"] and section.capacity < unavailable:
                            raise SectionAdminError(
                                "New capacity is below the previously reported unavailable seats. "
                                "Confirm and update the latest availability before reducing capacity."
                            )
                    self.repository.update_section(section_id, section)
                self.repository.replace_meetings(section_id, meetings)
        except Error as exc:
            if exc.errno == 1062:
                raise SectionAdminError("This section number already exists for the course and term.") from exc
            if exc.errno == 1452:
                raise SectionAdminError("The selected course or term no longer exists.") from exc
            raise
        return section_id
