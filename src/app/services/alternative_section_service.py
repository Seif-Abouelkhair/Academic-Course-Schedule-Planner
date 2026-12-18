ELIGIBLE = "eligible"


class AlternativeSectionService:
    """FR-14: Suggests other sections of the same course.

    Suggestions are offered when a section conflicts with the plan or is
    unavailable. ScheduleService compares meeting times; this service
    adds the prerequisite check and the messages shown to the student.
    """

    def __init__(self, schedule_service, prerequisite_checker):

        self.schedule_service = schedule_service
        self.prerequisite_checker = prerequisite_checker

    def _build_suggestion(
        self,
        student_id,
        plan,
        section,
        reasons,
        other_sections,
        term_sections,
        replace_section_id
    ):

        suggestion = {
            "section": section,
            "reasons": reasons,
            "suitable": [],
            "unverified": [],
            "excluded": [],
            "replace_section_id": replace_section_id,
            "message": None
        }

        eligibility = self.prerequisite_checker.check(
            student_id,
            section.course_id
        )

        # Every section of a course shares the same prerequisites.
        if eligibility["status"] != ELIGIBLE:

            suggestion["message"] = (
                f"Prerequisite eligibility for {section.course_code} is "
                "not confirmed, so no alternative section can be selected."
            )

            return suggestion

        suggestion.update(
            self.schedule_service.suggest_alternatives(
                section,
                term_sections,
                other_sections
            )
        )

        if not suggestion["suitable"]:

            suggestion["message"] = (
                "No conflict-free alternative section was found for "
                f"{section.course_code} in {plan['term_name']}."
            )

            if suggestion["unverified"]:
                suggestion["message"] += (
                    " The sections below could not be fully checked."
                )

        return suggestion

    # FR-14: Saved sections that conflict or became unavailable
    def suggest_for_plan(
        self,
        student_id,
        plan,
        sections,
        term_sections,
        conflicts
    ):

        suggestions = []

        for section in sections:

            reasons = [
                f"Schedule conflict: {conflict['message']}"
                for conflict in conflicts
                if section.section_id in (
                    conflict["first"]["section_id"],
                    conflict["second"]["section_id"]
                )
            ]

            if section.unavailable_reason:
                reasons.append(section.unavailable_reason)

            if not reasons:
                continue

            suggestions.append(self._build_suggestion(
                student_id,
                plan,
                section,
                reasons,
                [
                    other for other in sections
                    if other.section_id != section.section_id
                ],
                term_sections,
                section.section_id
            ))

        return suggestions

    # FR-14: A section the student tried to add or switch to
    def suggest_for_request(
        self,
        student_id,
        plan,
        requested,
        sections,
        term_sections
    ):
        """Returns None when alternatives would not solve the problem."""

        if requested is None or requested.term_id != plan["term_id"]:
            return None

        if any(
            section.section_id == requested.section_id
            for section in sections
        ):
            return None

        # Another section of the course is replaced, not duplicated.
        planned_section = next(
            (
                section for section in sections
                if section.course_id == requested.course_id
            ),
            None
        )

        other_sections = [
            section for section in sections
            if section.course_id != requested.course_id
        ]

        reasons = [
            f"Schedule conflict: {conflict['message']}"
            for conflict in self.schedule_service.find_conflicts_with(
                requested,
                other_sections
            )
        ]

        if requested.unavailable_reason:
            reasons.append(requested.unavailable_reason)

        if not reasons:
            return None

        return self._build_suggestion(
            student_id,
            plan,
            requested,
            reasons,
            other_sections,
            [
                section for section in term_sections
                if planned_section is None
                or section.section_id != planned_section.section_id
            ],
            planned_section.section_id if planned_section else None
        )
