from math import ceil


class CourseService:

    PAGE_SIZE = 10

    def __init__(self, course_repository):
        self.repository = course_repository

    @staticmethod
    def parse_integer(value, label, errors, minimum=1):

        if value is None or value == "":
            return None

        try:
            number = int(value)

            if number < minimum:
                raise ValueError

            return number

        except (ValueError, TypeError):
            errors.append(
                f"{label} must be an integer "
                f"greater than or equal to {minimum}."
            )
            return None

    def get_catalog(self, arguments, include_inactive=False):

        errors = []

        departments = self.repository.get_departments(
            include_inactive
        )

        terms = self.repository.get_terms()

        filters = {
            "q": arguments.get("q", "").strip(),
            "department": arguments.get(
                "department", ""
            ).strip(),
            "min_credits": self.parse_integer(
                arguments.get("min_credits"),
                "Minimum credits",
                errors,
                minimum=0
            ),
            "max_credits": self.parse_integer(
                arguments.get("max_credits"),
                "Maximum credits",
                errors,
                minimum=0
            ),
            "term_id": self.parse_integer(
                arguments.get("term_id"),
                "Academic term",
                errors
            )
        }

        page = self.parse_integer(
            arguments.get("page", "1"),
            "Page number",
            errors
        ) or 1

        if len(filters["q"]) > 150:
            errors.append(
                "Search keywords cannot exceed 150 characters."
            )

        valid_departments = {
            row["department"] for row in departments
        }

        if (
            filters["department"]
            and filters["department"] not in valid_departments
        ):
            errors.append("Invalid department.")

        valid_terms = {
            row["term_id"] for row in terms
        }

        if (
            filters["term_id"] is not None
            and filters["term_id"] not in valid_terms
        ):
            errors.append("Invalid academic term.")

        minimum = filters["min_credits"]
        maximum = filters["max_credits"]

        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            errors.append(
                "Minimum credits cannot exceed maximum credits."
            )

        courses = []
        total = 0
        total_pages = 1

        if not errors:

            courses, total = self.repository.search_courses(
                filters,
                include_inactive=include_inactive,
                page=page,
                per_page=self.PAGE_SIZE
            )

            total_pages = max(
                1, ceil(total / self.PAGE_SIZE)
            )

            if page > total_pages:

                page = total_pages

                courses, total = self.repository.search_courses(
                    filters,
                    include_inactive=include_inactive,
                    page=page,
                    per_page=self.PAGE_SIZE
                )

        return {
            "courses": courses,
            "departments": departments,
            "terms": terms,
            "filters": filters,
            "errors": errors,
            "page": page,
            "total": total,
            "total_pages": total_pages,
            "include_inactive": include_inactive
        }