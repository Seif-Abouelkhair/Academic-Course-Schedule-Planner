import logging
from datetime import date

from mysql.connector import Error as DatabaseError
from mysql.connector.errors import IntegrityError

from ..models.semester_plan import PLAN_NAME_MAX_LENGTH, SemesterPlan
from ..repositories.repository_factory import RepositoryFactory

from .alternative_section_service import AlternativeSectionService
from .plan_review_service import PlanReviewService
from .schedule_service import ScheduleService


logger = logging.getLogger(__name__)


ELIGIBLE = "eligible"
INELIGIBLE = "ineligible"
REQUIRES_CONFIRMATION = "requires_confirmation"

ELIGIBILITY_STATUSES = (ELIGIBLE, INELIGIBLE, REQUIRES_CONFIRMATION)

TRUE_VALUES = ("1", "true", "on", "yes")


# ----------------------------------------------------------------------
# FR-07 integration: adapter around Mohab's PrerequisiteService
# ----------------------------------------------------------------------

def load_prerequisite_service():
    """Return Mohab's PrerequisiteService, or None if not available yet."""

    try:
        from .prerequisite_service import PrerequisiteService
    except ImportError:
        return None

    return PrerequisiteService()


def _requires_confirmation(reason):

    return {
        "status": REQUIRES_CONFIRMATION,
        "unmet": [],
        "reasons": [reason]
    }


def normalize_eligibility(result):
    """Convert the prerequisite service result to the agreed structure:

    {"status": "eligible" | "ineligible" | "requires_confirmation",
     "unmet": [...], "reasons": [...]}

    Anything unexpected is treated as requires_confirmation, never
    as eligible (SRS FR-07).
    """

    if not isinstance(result, dict):
        return _requires_confirmation(
            "The prerequisite check returned an unexpected result."
        )

    status = result.get("status")

    if status == "unverified":
        status = REQUIRES_CONFIRMATION

    if status not in ELIGIBILITY_STATUSES:

        eligible_flag = result.get(
            "eligible",
            result.get("is_eligible")
        )

        if eligible_flag is True and not result.get(
            "requires_confirmation"
        ):
            status = ELIGIBLE
        elif eligible_flag is False:
            status = INELIGIBLE
        else:
            status = REQUIRES_CONFIRMATION

    unmet = (
        result.get("unmet")
        or result.get("unsatisfied")
        or result.get("unmet_prerequisites")
        or []
    )

    reasons = list(result.get("reasons") or [])
    if result.get("message"):
        reasons.append(result["message"])
    for item in list(result.get("unsatisfied") or []) + list(result.get("unverified") or []):
        if isinstance(item, dict) and item.get("reason"):
            reasons.append(f"{_describe_unmet(item)}: {item['reason']}")

    return {
        "status": status,
        "unmet": list(unmet),
        "reasons": reasons
    }


class PrerequisiteChecker:

    def __init__(self, prerequisite_service=None):

        self.prerequisite_service = prerequisite_service

    def check(self, student_id, course_id):

        service = (
            self.prerequisite_service
            or load_prerequisite_service()
        )

        if service is None:
            return _requires_confirmation(
                "The prerequisite eligibility service is not "
                "available yet."
            )

        try:
            result = service.check_eligibility(student_id, course_id)
        except Exception:
            logger.exception("Prerequisite eligibility check failed.")
            return _requires_confirmation(
                "Prerequisite eligibility could not be checked."
            )

        return normalize_eligibility(result)


def _describe_unmet(item):

    if isinstance(item, dict):

        code = item.get("course_code") or item.get("code") or ""
        title = item.get("course_title") or item.get("title") or ""
        minimum_grade = item.get("minimum_grade")

        text = f"{code} {title}".strip() or "Unknown course"

        if minimum_grade:
            text += f" (minimum grade {minimum_grade})"

        return text

    return str(item)


def parse_id(value):

    try:
        parsed = int(str(value).strip())
    except (TypeError, ValueError):
        return None

    return parsed if parsed > 0 else None


class SemesterPlanService:

    def __init__(
        self,
        plan_repository=None,
        section_repository=None,
        schedule_service=None,
        prerequisite_checker=None
    ):

        self.plan_repository = (
            plan_repository
            or RepositoryFactory.create_semester_plan_repository()
        )

        self.section_repository = (
            section_repository
            or RepositoryFactory.create_section_repository()
        )

        self.schedule_service = (
            schedule_service
            or ScheduleService(self.section_repository)
        )

        self.prerequisite_checker = (
            prerequisite_checker
            or PrerequisiteChecker()
        )

        self.alternative_service = AlternativeSectionService(
            self.schedule_service,
            self.prerequisite_checker
        )

        self.review_service = PlanReviewService()

    @staticmethod
    def _today():
        return date.today()

    # ------------------------------------------------------------------
    # FR-09: Semester plans
    # ------------------------------------------------------------------

    def get_plans(self, student_id):

        return self.plan_repository.find_by_student_id(student_id)

    def get_plan(self, student_id, plan_id):

        return self.plan_repository.find_by_id(plan_id, student_id)

    def get_available_terms(self):

        return self.plan_repository.get_available_terms(self._today())

    def create_plan(self, student_id, term_id, plan_name, is_preferred):
        """Returns (success, messages, plan_id)."""

        errors = []

        parsed_term_id = parse_id(term_id)

        plan_name = (plan_name or "").strip()

        preferred = str(is_preferred or "").strip().lower() in TRUE_VALUES

        if parsed_term_id is None:
            errors.append("Please select an academic term.")

        if not plan_name:
            errors.append("Please enter a plan name.")
        elif len(plan_name) > PLAN_NAME_MAX_LENGTH:
            errors.append(
                f"Plan name must not exceed {PLAN_NAME_MAX_LENGTH} "
                "characters."
            )

        if errors:
            return False, errors, None

        term = self.plan_repository.find_term_by_id(parsed_term_id)

        if term is None or term["end_date"] < self._today():
            return False, [
                "The selected academic term is not available for planning."
            ], None

        duplicate_message = (
            f"You already have a plan named \"{plan_name}\" for "
            f"{term['term_name']}. Please choose a different name."
        )

        if self.plan_repository.plan_name_exists(
            student_id,
            parsed_term_id,
            plan_name
        ):
            return False, [duplicate_message], None

        plan = SemesterPlan(
            student_id=student_id,
            term_id=parsed_term_id,
            plan_name=plan_name,
            is_preferred=preferred
        )

        try:
            plan_id = self.plan_repository.create(plan)
        except IntegrityError:
            return False, [duplicate_message], None

        message = (
            f"Semester plan \"{plan_name}\" was created for "
            f"{term['term_name']}."
        )

        if preferred:
            message += " It is now your preferred plan for this term."

        return True, [message], plan_id

    def set_preferred_plan(self, student_id, plan_id):

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."]

        self.plan_repository.set_preferred(
            plan["plan_id"],
            student_id,
            plan["term_id"]
        )

        return True, [
            f"\"{plan['plan_name']}\" is now your preferred plan for "
            f"{plan['term_name']}."
        ]

    # ------------------------------------------------------------------
    # Plan details, credit hours and timetable
    # ------------------------------------------------------------------

    def _get_planned_sections(self, student_id, plan_id):

        rows = self.plan_repository.get_planned_sections(
            plan_id,
            student_id
        )

        return self.schedule_service.build_sections(rows)

    @staticmethod
    def calculate_total_credits(sections):

        return sum(section.credit_hours for section in sections)

    def get_plan_details(
        self,
        student_id,
        plan_id,
        requested_section_id=None
    ):
        """Everything needed to display one saved plan.

        requested_section_id is a section the student just failed to
        select; alternatives to it are suggested when possible (FR-14).
        """

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return None

        planned_rows = self.plan_repository.get_planned_sections(
            plan_id,
            student_id
        )

        sections = self.schedule_service.build_sections(planned_rows)

        analysis = self.schedule_service.analyze(sections)

        timetable = self.schedule_service.build_weekly_timetable(
            sections,
            analysis
        )

        planned_ids = {section.section_id for section in sections}

        planned_course_ids = {section.course_id for section in sections}

        term_sections = self.schedule_service.build_sections(
            self.section_repository.find_active_by_term(plan["term_id"])
        )

        available_sections = [
            {
                "section": section,
                "course_already_planned": (
                    section.course_id in planned_course_ids
                )
            }
            for section in term_sections
            if section.section_id not in planned_ids
        ]

        replacement_options = {
            planned.section_id: [
                section
                for section in term_sections
                if section.course_id == planned.course_id
                and section.section_id != planned.section_id
            ]
            for planned in sections
        }

        # FR-14: Show why a replacement option would be refused
        replacement_notes = {
            planned.section_id: {
                option.section_id: self.schedule_service
                .evaluate_alternative(
                    option,
                    [
                        section for section in sections
                        if section.section_id != planned.section_id
                    ]
                )[0]
                for option in replacement_options[planned.section_id]
            }
            for planned in sections
        }

        return {
            "plan": plan,
            "sections": sections,
            "total_credit_hours": self.calculate_total_credits(sections),
            "analysis": analysis,
            "timetable": timetable,
            "available_sections": available_sections,
            "replacement_options": replacement_options,
            "replacement_notes": replacement_notes,
            "alternatives": self.alternative_service.suggest_for_plan(
                student_id,
                plan,
                sections,
                term_sections,
                analysis["conflicts"]
            ),
            "requested_alternatives": (
                self._suggest_for_requested_section(
                    student_id,
                    plan,
                    requested_section_id,
                    sections,
                    term_sections
                )
            ),
            "review": self.review_service.review_plan(
                sections,
                planned_rows
            )
        }

    def _suggest_for_requested_section(
        self,
        student_id,
        plan,
        requested_section_id,
        sections,
        term_sections
    ):

        parsed_section_id = parse_id(requested_section_id)

        if parsed_section_id is None:
            return None

        row = self.section_repository.find_by_id(parsed_section_id)

        if row is None:
            return None

        return self.alternative_service.suggest_for_request(
            student_id,
            plan,
            self.schedule_service.build_sections([row])[0],
            sections,
            term_sections
        )

    # ------------------------------------------------------------------
    # FR-15: Save a plan
    # ------------------------------------------------------------------

    def save_plan(self, student_id, plan_id):
        """Returns (success, messages, warnings).

        Sections are stored as soon as they are added. Saving records
        the last-updated time and accepts the current section details.
        """

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."], []

        try:
            self.plan_repository.save_plan(plan_id, student_id)
        except DatabaseError:
            logger.exception("Saving a semester plan failed.")
            return False, [
                "The plan could not be saved. Please try again."
            ], []

        sections = self._get_planned_sections(student_id, plan_id)

        warnings = [
            f"{section.label} still needs your attention: "
            f"{section.unavailable_reason}"
            for section in sections
            if section.unavailable_reason
        ]

        if self.schedule_service.find_conflicts(sections):
            warnings.append(
                "The saved plan still contains schedule conflicts."
            )

        return True, [
            f"\"{plan['plan_name']}\" was saved. You can reopen it at "
            "any time from Semester Plans."
        ], warnings

    # ------------------------------------------------------------------
    # FR-10 / FR-11: Candidate section validation
    # ------------------------------------------------------------------

    def _validate_candidate(
        self,
        student_id,
        plan,
        section_row,
        current_sections,
        replacing_section_id=None
    ):
        """Returns (errors, warnings)."""

        errors = []
        warnings = []

        if section_row is None:
            return ["The selected section does not exist."], warnings

        label = (
            f"{section_row['course_code']} - Section "
            f"{section_row['section_number']}"
        )

        other_sections = [
            section
            for section in current_sections
            if section.section_id != replacing_section_id
        ]

        if section_row["term_id"] != plan["term_id"]:
            errors.append(
                f"{label} is not offered in {plan['term_name']}."
            )

        if not section_row.get("is_active"):
            errors.append(f"{label} is not active.")

        if not section_row.get("course_is_active", True):
            errors.append(
                f"{section_row['course_code']} is not currently offered."
            )

        if any(
            section.section_id == section_row["section_id"]
            for section in other_sections
        ):
            errors.append(f"{label} is already in this plan.")

        elif any(
            section.course_id == section_row["course_id"]
            for section in other_sections
        ):
            errors.append(
                f"Another section of {section_row['course_code']} is "
                "already in this plan. Use Replace to change sections."
            )

        available_seats = section_row.get("available_seats")

        if available_seats is None:
            errors.append(
                f"Seat availability for {label} is not currently "
                "available. The section cannot be selected until seats are confirmed."
            )
        elif available_seats <= 0:
            errors.append(f"{label} has no available seats.")

        # Structural problems make further checks meaningless.
        if errors:
            return errors, warnings

        eligibility = self.prerequisite_checker.check(
            student_id,
            section_row["course_id"]
        )

        if eligibility["status"] == INELIGIBLE:

            unmet = ", ".join(
                _describe_unmet(item) for item in eligibility["unmet"]
            )

            message = (
                "You do not meet the prerequisites for "
                f"{section_row['course_code']}."
            )

            if unmet:
                message += f" Unmet prerequisites: {unmet}."

            errors.append(message)
            errors.extend(eligibility["reasons"])

        elif eligibility["status"] == REQUIRES_CONFIRMATION:

            errors.append(
                "Prerequisite eligibility for "
                f"{section_row['course_code']} could not be confirmed, "
                "so the section was not added."
            )
            errors.extend(eligibility["reasons"])

        candidate = self.schedule_service.build_sections([section_row])[0]

        conflicts = self.schedule_service.find_conflicts_with(
            candidate,
            other_sections
        )

        for conflict in conflicts:
            errors.append(f"Schedule conflict: {conflict['message']}")

        if not candidate.has_verified_meetings:
            warnings.append(
                f"Meeting times for {label} are missing or incomplete, "
                "so it is marked as unverified in your timetable."
            )

        return errors, warnings

    # FR-27: Public entry point so other services (plan duplication)
    # apply exactly the same rules as adding a section (FR-10/FR-12).
    def validate_section_for_plan(
        self,
        student_id,
        plan,
        section_row,
        current_sections
    ):
        """Returns (errors, warnings)."""

        return self._validate_candidate(
            student_id,
            plan,
            section_row,
            current_sections
        )

    # ------------------------------------------------------------------
    # FR-10: Add a section
    # ------------------------------------------------------------------

    def add_section(self, student_id, plan_id, section_id):
        """Returns (success, messages, warnings)."""

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."], []

        parsed_section_id = parse_id(section_id)

        if parsed_section_id is None:
            return False, ["Please select a course section."], []

        section_row = self.section_repository.find_by_id(
            parsed_section_id
        )

        current_sections = self._get_planned_sections(student_id, plan_id)

        errors, warnings = self._validate_candidate(
            student_id,
            plan,
            section_row,
            current_sections
        )

        if errors:
            return False, errors, warnings

        try:
            added = self.plan_repository.add_section(
                plan_id,
                student_id,
                parsed_section_id
            )
        except IntegrityError:
            return False, ["That section is already in this plan."], []
        except DatabaseError:
            logger.exception("Adding a planned section failed.")
            return False, [
                "The section could not be added. Please try again."
            ], []

        if not added:
            return False, ["The section could not be added."], []

        total = (
            self.calculate_total_credits(current_sections)
            + int(section_row["credit_hours"])
        )

        return True, [
            f"{section_row['course_code']} - Section "
            f"{section_row['section_number']} was added to "
            f"\"{plan['plan_name']}\". Total planned credit hours: "
            f"{total}."
        ], warnings

    # ------------------------------------------------------------------
    # FR-11: Remove or replace a section
    # ------------------------------------------------------------------

    def remove_section(self, student_id, plan_id, section_id):
        """Returns (success, messages)."""

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."]

        parsed_section_id = parse_id(section_id)

        current_sections = self._get_planned_sections(student_id, plan_id)

        removed_section = next(
            (
                section
                for section in current_sections
                if section.section_id == parsed_section_id
            ),
            None
        )

        if removed_section is None:
            return False, ["The selected section is not in this plan."]

        try:
            removed = self.plan_repository.remove_section(
                plan_id,
                student_id,
                parsed_section_id
            )
        except DatabaseError:
            logger.exception("Removing a planned section failed.")
            removed = 0

        if not removed:
            return False, [
                "The section could not be removed. Please try again."
            ]

        total = (
            self.calculate_total_credits(current_sections)
            - removed_section.credit_hours
        )

        return True, [
            f"{removed_section.label} was removed from "
            f"\"{plan['plan_name']}\". Total planned credit hours: "
            f"{total}."
        ]

    def replace_section(
        self,
        student_id,
        plan_id,
        old_section_id,
        new_section_id
    ):
        """Returns (success, messages, warnings).

        On any failure the original section stays in the plan.
        """

        plan = self.get_plan(student_id, plan_id)

        if plan is None:
            return False, ["Semester plan not found."], []

        parsed_old_id = parse_id(old_section_id)
        parsed_new_id = parse_id(new_section_id)

        current_sections = self._get_planned_sections(student_id, plan_id)

        old_section = next(
            (
                section
                for section in current_sections
                if section.section_id == parsed_old_id
            ),
            None
        )

        if old_section is None:
            return False, ["The selected section is not in this plan."], []

        if parsed_new_id is None:
            return False, ["Please select a replacement section."], []

        if parsed_new_id == parsed_old_id:
            return False, [
                "Please select a different section as the replacement."
            ], []

        new_row = self.section_repository.find_by_id(parsed_new_id)

        if new_row is None:
            return False, ["The selected section does not exist."], []

        if new_row["course_id"] != old_section.course_id:
            return False, [
                "The replacement must be another section of "
                f"{old_section.course_code}."
            ], []

        errors, warnings = self._validate_candidate(
            student_id,
            plan,
            new_row,
            current_sections,
            replacing_section_id=parsed_old_id
        )

        kept_message = f"Your original section {old_section.label} was kept."

        if errors:
            return False, errors + [kept_message], warnings

        try:
            replaced = self.plan_repository.replace_section(
                plan_id,
                student_id,
                parsed_old_id,
                parsed_new_id
            )
        except DatabaseError:
            logger.exception("Replacing a planned section failed.")
            replaced = False

        if not replaced:
            return False, [
                "The replacement could not be saved.",
                kept_message
            ], []

        total = (
            self.calculate_total_credits(current_sections)
            - old_section.credit_hours
            + int(new_row["credit_hours"])
        )

        return True, [
            f"{old_section.label} was replaced with Section "
            f"{new_row['section_number']} in \"{plan['plan_name']}\". "
            f"Total planned credit hours: {total}."
        ], warnings
