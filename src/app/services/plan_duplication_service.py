"""FR-27: Duplicate an owned semester plan into a new draft.

The new plan name, plan ownership, the term's planning window and every
section (course eligibility, section availability and scheduling
conflicts) are validated with the same rules used when a section is
added to a plan (FR-10/FR-12). Duplication is all-or-nothing: if any
section fails validation, nothing is created. The copy itself runs in a
single database transaction in the repository, and the original plan is
never modified.
"""

import logging

from mysql.connector import Error as DatabaseError
from mysql.connector.errors import IntegrityError

from ..models.semester_plan import PLAN_NAME_MAX_LENGTH
from .semester_plan_service import SemesterPlanService


logger = logging.getLogger(__name__)

DUPLICATE_KEY_ERROR = 1062

COPY_PREFIX = "Copy of "

ORIGINAL_KEPT = "The original plan was not changed."


class PlanDuplicationService:

    def __init__(self, plan_service=None):

        self.plan_service = plan_service or SemesterPlanService()
        self.plan_repository = self.plan_service.plan_repository
        self.section_repository = self.plan_service.section_repository

    def get_plan(self, student_id, plan_id):

        return self.plan_service.get_plan(student_id, plan_id)

    @staticmethod
    def suggest_name(plan):

        return (COPY_PREFIX + str(plan["plan_name"]))[:PLAN_NAME_MAX_LENGTH]

    @staticmethod
    def validate_name(new_plan_name):
        """Returns (clean_name, errors)."""

        name = str(new_plan_name or "").strip()

        if not name:
            return name, ["Please enter a name for the new plan."]

        if len(name) > PLAN_NAME_MAX_LENGTH:
            return name, [
                f"Plan name must not exceed {PLAN_NAME_MAX_LENGTH} characters."
            ]

        return name, []

    def validate_sections(self, student_id, plan):
        """Re-validate every source section against current data.

        Returns (section_ids, validated_sections, errors, warnings).
        """

        rows = self.plan_repository.get_planned_sections(
            plan["plan_id"], student_id
        )

        section_ids = [row["section_id"] for row in rows]

        validated = []
        errors = []
        warnings = []

        for row in rows:

            # Fresh section data: availability may have changed since the
            # source plan was created.
            section_row = self.section_repository.find_by_id(row["section_id"])

            section_errors, section_warnings = (
                self.plan_service.validate_section_for_plan(
                    student_id, plan, section_row, validated
                )
            )

            if section_errors:
                errors.extend(section_errors)
                continue

            warnings.extend(section_warnings)
            validated.extend(
                self.plan_service.schedule_service.build_sections([section_row])
            )

        return section_ids, validated, errors, warnings

    def duplicate(self, student_id, plan_id, new_plan_name):
        """Returns (success, messages, warnings, new_plan_id)."""

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."], [], None

        name, errors = self.validate_name(new_plan_name)

        if errors:
            return False, errors, [], None

        term = self.plan_repository.find_term_by_id(plan["term_id"])

        if term is None or term["end_date"] < self.plan_service._today():
            return False, [
                f"{plan['term_name']} is no longer available for planning, "
                "so the plan cannot be duplicated as a new draft.",
                ORIGINAL_KEPT,
            ], [], None

        duplicate_message = (
            f"You already have a plan named \"{name}\" for "
            f"{plan['term_name']}. Please choose a different name."
        )

        if self.plan_repository.plan_name_exists(
            student_id, plan["term_id"], name
        ):
            return False, [duplicate_message], [], None

        section_ids, validated, section_errors, warnings = (
            self.validate_sections(student_id, plan)
        )

        if section_errors:
            return False, [
                f"\"{plan['plan_name']}\" could not be duplicated because "
                "some of its sections can no longer be planned:",
                *section_errors,
                ORIGINAL_KEPT,
            ], warnings, None

        try:
            new_plan_id = self.plan_repository.duplicate_plan(
                plan["plan_id"], student_id, name, section_ids
            )
        except IntegrityError as error:
            if getattr(error, "errno", None) == DUPLICATE_KEY_ERROR:
                return False, [duplicate_message], [], None
            logger.exception("Duplicating a semester plan failed.")
            return False, [
                "The plan could not be duplicated. Please try again.",
                ORIGINAL_KEPT,
            ], [], None
        except DatabaseError:
            logger.exception("Duplicating a semester plan failed.")
            return False, [
                "The plan could not be duplicated. Please try again.",
                ORIGINAL_KEPT,
            ], [], None

        if new_plan_id is None:
            return False, [
                "The original plan changed while it was being copied. "
                "Please review it and try again.",
                ORIGINAL_KEPT,
            ], [], None

        total = sum(section.credit_hours for section in validated)

        return True, [
            f"\"{plan['plan_name']}\" was duplicated as \"{name}\" with "
            f"{len(validated)} section(s) and {total} credit hours. "
            + ORIGINAL_KEPT
        ], warnings, new_plan_id
