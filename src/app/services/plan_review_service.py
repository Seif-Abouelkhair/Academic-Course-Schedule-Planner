ISSUE_UNAVAILABLE = "unavailable"
ISSUE_CHANGED = "changed"


def _describe_seats(value):

    return "unknown" if value is None else str(value)


class PlanReviewService:
    """FR-15: Flags saved selections that need the student's attention.

    Two kinds of issue are reported:

    - unavailable: the section cannot currently be selected. The flag
      remains until the section is replaced, removed or available again.
    - changed: capacity or meeting details differ from those the student
      last saved. Saving the plan accepts the current details.
    """

    @staticmethod
    def _issue(kind, message):

        return {"type": kind, "message": message}

    def review_section(self, section, planned_row):

        issues = []

        reason = section.unavailable_reason

        if reason:
            issues.append(self._issue(ISSUE_UNAVAILABLE, reason))

        # Plans saved before this feature existed have no baseline.
        if planned_row.get("reviewed_at") is None:
            return issues

        saved_capacity = planned_row.get("reviewed_capacity")

        if saved_capacity != section.capacity:
            issues.append(self._issue(
                ISSUE_CHANGED,
                f"Total capacity changed from "
                f"{_describe_seats(saved_capacity)} to "
                f"{_describe_seats(section.capacity)}."
            ))

        saved_seats = planned_row.get("reviewed_available_seats")

        if saved_seats != section.available_seats:
            issues.append(self._issue(
                ISSUE_CHANGED,
                f"Available seats changed from "
                f"{_describe_seats(saved_seats)} to "
                f"{_describe_seats(section.available_seats)}."
            ))

        saved_meetings = planned_row.get("reviewed_meetings") or ""
        current_meetings = planned_row.get("current_meetings") or ""

        if saved_meetings != current_meetings:
            issues.append(self._issue(
                ISSUE_CHANGED,
                "Meeting details changed from "
                f"{saved_meetings or 'not available'} to "
                f"{current_meetings or 'not available'}."
            ))

        return issues

    def review_plan(self, sections, planned_rows):
        """Returns the flagged sections of one saved plan."""

        rows_by_section = {
            row["section_id"]: row for row in planned_rows
        }

        flagged = []

        for section in sections:

            issues = self.review_section(
                section,
                rows_by_section.get(section.section_id, {})
            )

            if issues:
                flagged.append({"section": section, "issues": issues})

        return {
            "flagged": flagged,
            "flagged_section_ids": {
                item["section"].section_id for item in flagged
            },
            "has_changes": any(
                issue["type"] == ISSUE_CHANGED
                for item in flagged
                for issue in item["issues"]
            )
        }
