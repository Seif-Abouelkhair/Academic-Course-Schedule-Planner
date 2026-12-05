from dataclasses import dataclass
from datetime import time, timedelta
from typing import Optional


WEEK_DAYS = (
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday"
)


def to_minutes(value):
    """Convert a MySQL TIME value to minutes after midnight.

    mysql-connector returns TIME columns as datetime.timedelta.
    datetime.time objects and "HH:MM[:SS]" strings are also accepted.
    Returns None for missing or unreadable values.
    """

    if value is None:
        return None

    if isinstance(value, timedelta):
        return int(value.total_seconds() // 60)

    if isinstance(value, time):
        return value.hour * 60 + value.minute

    if isinstance(value, str):

        parts = value.strip().split(":")

        try:
            hours = int(parts[0])
            minutes = int(parts[1]) if len(parts) > 1 else 0
        except (ValueError, IndexError):
            return None

        return hours * 60 + minutes

    return None


def format_minutes(minutes):

    if minutes is None:
        return "N/A"

    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@dataclass
class MeetingTime:

    section_id: int
    day_of_week: Optional[str]
    start_minutes: Optional[int]
    end_minutes: Optional[int]
    location: Optional[str] = None
    meeting_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data):

        return cls(
            meeting_id=data.get("meeting_id"),
            section_id=data.get("section_id"),
            day_of_week=data.get("day_of_week"),
            start_minutes=to_minutes(data.get("start_time")),
            end_minutes=to_minutes(data.get("end_time")),
            location=data.get("location")
        )

    # FR-12: Incomplete meetings cannot be verified
    @property
    def is_complete(self):

        return (
            self.day_of_week in WEEK_DAYS
            and self.start_minutes is not None
            and self.end_minutes is not None
            and self.end_minutes > self.start_minutes
        )

    @property
    def start_label(self):
        return format_minutes(self.start_minutes)

    @property
    def end_label(self):
        return format_minutes(self.end_minutes)

    def to_dict(self):

        return {
            "meeting_id": self.meeting_id,
            "section_id": self.section_id,
            "day_of_week": self.day_of_week,
            "start_time": self.start_label,
            "end_time": self.end_label,
            "start_minutes": self.start_minutes,
            "end_minutes": self.end_minutes,
            "location": self.location,
            "is_complete": self.is_complete
        }
