from dataclasses import dataclass, field
from typing import List, Optional

from .meeting_time import MeetingTime


@dataclass
class Section:

    section_id: int
    course_id: int
    term_id: int
    section_number: str
    course_code: str
    course_title: str
    credit_hours: int
    capacity: Optional[int] = None
    available_seats: Optional[int] = None
    instructor: Optional[str] = None
    is_active: bool = True
    course_is_active: bool = True
    meetings: List[MeetingTime] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data, meetings=None):

        return cls(
            section_id=data["section_id"],
            course_id=data["course_id"],
            term_id=data["term_id"],
            section_number=data["section_number"],
            course_code=data["course_code"],
            course_title=data["course_title"],
            credit_hours=int(data["credit_hours"]),
            capacity=data.get("capacity"),
            available_seats=data.get("available_seats"),
            instructor=data.get("instructor"),
            is_active=bool(data.get("is_active", True)),
            course_is_active=bool(
                data.get("course_is_active", True)
            ),
            meetings=[
                meeting
                if isinstance(meeting, MeetingTime)
                else MeetingTime.from_dict(meeting)
                for meeting in (meetings or [])
            ]
        )

    @property
    def label(self):
        return f"{self.course_code} - Section {self.section_number}"

    # FR-10: Only reliable capacity data can reject a selection
    @property
    def seat_information_available(self):
        return self.available_seats is not None

    @property
    def is_full(self):

        return (
            self.available_seats is not None
            and self.available_seats <= 0
        )

    # FR-14/FR-15: Why the section cannot currently be selected
    @property
    def unavailable_reason(self):

        if not self.course_is_active:
            return "The course is not currently offered."

        if not self.is_active:
            return "The section is no longer active."

        if not self.seat_information_available:
            return "Seat availability is not confirmed."

        if self.is_full:
            return "The section has no available seats."

        return None

    # FR-12: A section without complete meetings is unverified
    @property
    def has_verified_meetings(self):

        return (
            len(self.meetings) > 0
            and all(meeting.is_complete for meeting in self.meetings)
        )

    def to_dict(self):

        return {
            "section_id": self.section_id,
            "course_id": self.course_id,
            "term_id": self.term_id,
            "section_number": self.section_number,
            "course_code": self.course_code,
            "course_title": self.course_title,
            "credit_hours": self.credit_hours,
            "capacity": self.capacity,
            "available_seats": self.available_seats,
            "instructor": self.instructor,
            "is_active": self.is_active,
            "course_is_active": self.course_is_active,
            "label": self.label,
            "is_full": self.is_full,
            "seat_information_available": (
                self.seat_information_available
            ),
            "has_verified_meetings": self.has_verified_meetings,
            "meetings": [
                meeting.to_dict() for meeting in self.meetings
            ]
        }
