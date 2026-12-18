from dataclasses import dataclass


@dataclass(frozen=True)
class Course:
    course_code: str
    course_title: str
    department: str
    credit_hours: int
    description: str | None = None
