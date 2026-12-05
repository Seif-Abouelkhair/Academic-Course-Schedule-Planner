from dataclasses import dataclass
from typing import Optional


@dataclass
class CompletedCourse:

    student_id: int
    course_id: int
    term_id: int
    grade: str
    earned_credits: int
    completed_course_id: Optional[int] = None

    @classmethod
    def from_dict(cls, data):

        return cls(
            completed_course_id=data.get(
                "completed_course_id"
            ),
            student_id=data["student_id"],
            course_id=data["course_id"],
            term_id=data["term_id"],
            grade=data["grade"],
            earned_credits=data["earned_credits"]
        )

    def to_dict(self):

        return {
            "completed_course_id": self.completed_course_id,
            "student_id": self.student_id,
            "course_id": self.course_id,
            "term_id": self.term_id,
            "grade": self.grade,
            "earned_credits": self.earned_credits
        }