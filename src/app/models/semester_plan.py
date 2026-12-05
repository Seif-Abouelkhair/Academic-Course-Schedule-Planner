from dataclasses import dataclass
from datetime import datetime
from typing import Optional


PLAN_NAME_MAX_LENGTH = 100


@dataclass
class SemesterPlan:

    student_id: int
    term_id: int
    plan_name: str
    is_preferred: bool = False
    plan_id: Optional[int] = None
    term_name: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @classmethod
    def from_dict(cls, data):

        return cls(
            plan_id=data.get("plan_id"),
            student_id=data["student_id"],
            term_id=data["term_id"],
            plan_name=data["plan_name"],
            is_preferred=bool(data.get("is_preferred", False)),
            term_name=data.get("term_name"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at")
        )

    def to_dict(self):

        return {
            "plan_id": self.plan_id,
            "student_id": self.student_id,
            "term_id": self.term_id,
            "plan_name": self.plan_name,
            "is_preferred": self.is_preferred,
            "term_name": self.term_name,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
