COLOR_COUNT = 8

MINUTES_PER_HOUR = 60


class TimetableLayoutService:
    """FR-13: Positions classes on a weekly time grid.

    Positions are percentages of the visible day, so the template and
    the stylesheet stay free of time calculations.
    """

    # FR-13: Every course in the plan receives its own colour
    @staticmethod
    def assign_colors(course_ids):
        """A course keeps its usual colour unless another course in the
        same plan already uses it; it then takes the next free colour.
        """

        colors = {}
        used = set()

        for course_id in sorted(set(course_ids)):

            color = course_id % COLOR_COUNT

            # More courses than colours: start reusing the palette.
            if len(used) == COLOR_COUNT:
                used.clear()

            while color in used:
                color = (color + 1) % COLOR_COUNT

            used.add(color)
            colors[course_id] = color

        return colors

    # FR-13: Overlapping classes are displayed side by side
    @staticmethod
    def _assign_lanes(sessions):

        groups = []
        group_end = None

        for session in sessions:

            if group_end is None or session["start_minutes"] >= group_end:
                groups.append([])
                group_end = session["end_minutes"]
            else:
                group_end = max(group_end, session["end_minutes"])

            groups[-1].append(session)

        for group in groups:

            lane_ends = []

            for session in group:

                for lane, lane_end in enumerate(lane_ends):

                    if session["start_minutes"] >= lane_end:
                        session["lane"] = lane
                        lane_ends[lane] = session["end_minutes"]
                        break

                else:
                    session["lane"] = len(lane_ends)
                    lane_ends.append(session["end_minutes"])

            for session in group:
                session["lane_count"] = len(lane_ends)

    def apply(self, days):
        """Add grid positions to every session.

        `days` is a list of {"day": ..., "sessions": [...]} where the
        sessions are sorted by start time. Returns the visible hours.
        """

        sessions = [
            session for day in days for session in day["sessions"]
        ]

        if not sessions:
            return {"hours": [], "hour_count": 0}

        first_hour = (
            min(session["start_minutes"] for session in sessions)
            // MINUTES_PER_HOUR
        )

        # Round the latest end time up to a full hour.
        last_hour = -(
            -max(session["end_minutes"] for session in sessions)
            // MINUTES_PER_HOUR
        )

        day_start = first_hour * MINUTES_PER_HOUR
        day_length = (last_hour - first_hour) * MINUTES_PER_HOUR

        for day in days:

            self._assign_lanes(day["sessions"])

            for session in day["sessions"]:

                duration = (
                    session["end_minutes"] - session["start_minutes"]
                )

                width = 100 / session["lane_count"]

                session["top"] = round(
                    (session["start_minutes"] - day_start)
                    / day_length * 100,
                    3
                )
                session["height"] = round(duration / day_length * 100, 3)
                session["left"] = round(session["lane"] * width, 3)
                session["width"] = round(width, 3)

        return {
            "hours": [
                f"{hour:02d}:00" for hour in range(first_hour, last_hour)
            ],
            "hour_count": last_hour - first_hour
        }
