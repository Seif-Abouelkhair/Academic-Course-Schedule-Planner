"""Interchangeable repeat-attempt selection policies for GPA computation."""

from abc import ABC, abstractmethod
from decimal import Decimal


def chronology(record):
    return (str(record.get("start_date") or ""), record.get("term_id", 0),
            record.get("completed_course_id", 0))


class AttemptSelectionStrategy(ABC):
    @abstractmethod
    def select(self, records, grade_points):
        """Return the eligible attempts selected by this repeat policy."""


class AllAttemptsStrategy(AttemptSelectionStrategy):
    def select(self, records, grade_points):
        return list(records)


class SingleAttemptStrategy(AttemptSelectionStrategy):
    """Shared algorithm; the ranking criterion is supplied by the subclass."""

    def select(self, records, grade_points):
        selected = {}
        for record in records:
            key = record["course_id"]
            if key not in selected or self.rank(record, grade_points) > self.rank(selected[key], grade_points):
                selected[key] = record
        return list(selected.values())

    @abstractmethod
    def rank(self, record, grade_points):
        """Return a deterministic comparison key."""


class LatestAttemptStrategy(SingleAttemptStrategy):
    def rank(self, record, grade_points):
        return chronology(record)


class BestAttemptStrategy(SingleAttemptStrategy):
    def rank(self, record, grade_points):
        grade = str(record.get("grade") or "").strip().upper()
        return Decimal(str(grade_points[grade])), chronology(record)


def strategy_for(policy):
    strategies = {
        "all_attempts": AllAttemptsStrategy,
        "latest_attempt": LatestAttemptStrategy,
        "best_attempt": BestAttemptStrategy,
    }
    if policy not in strategies:
        raise ValueError("Invalid repeat-course policy.")
    return strategies[policy]()
