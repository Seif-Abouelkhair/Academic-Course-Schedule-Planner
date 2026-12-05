from datetime import date

from flask import (
    Blueprint,
    render_template,
    request,
    g,
    abort
)

from ..repositories.repository_factory import RepositoryFactory
from ..services.course_service import CourseService
from ..services.prerequisite_service import PrerequisiteService

from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


course_bp = Blueprint(
    "course",
    __name__,
    url_prefix="/courses"
)


@course_bp.route("/", methods=["GET"])
@role_required("student", "admin")
def catalog():

    repository = RepositoryFactory.create_course_repository()

    service = CourseService(repository)

    is_admin = g.current_user["role"] == "admin"

    catalog_data = service.get_catalog(
        request.args,
        include_inactive=is_admin
    )

    return render_template(
        "student/course_catalog.html",
        **catalog_data,
        is_admin=is_admin
    )


@course_bp.route("/<int:course_id>", methods=["GET"])
@role_required("student", "admin")
def details(course_id):

    repository = RepositoryFactory.create_course_repository()

    is_admin = g.current_user["role"] == "admin"

    course = repository.find_course_by_id(course_id)

    if not course:
        abort(404)

    if not is_admin and not course["is_active"]:
        abort(404)

    terms = repository.get_terms()

    selected_term = request.args.get("term_id")

    errors = []

    term_id = None

    if selected_term:

        try:

            term_id = int(selected_term)

            if term_id not in {
                term["term_id"] for term in terms
            }:

                raise ValueError

        except (ValueError, TypeError):

            errors.append("Invalid academic term.")
            term_id = None

    elif terms:

        today = date.today()

        current_term = next(
            (
                term for term in terms
                if term["start_date"] <= today <= term["end_date"]
            ),
            None
        )

        term_id = (
            current_term or terms[0]
        )["term_id"]

    prerequisites = repository.get_prerequisites(course_id)

    sections = []

    if term_id is not None:

        sections = repository.get_sections(
            course_id,
            term_id,
            include_inactive=is_admin
        )

        for section in sections:

            section["meetings"] = (
                repository.get_meeting_times(
                    section["section_id"]
                )
            )

    eligibility = None

    if not is_admin:

        service = PrerequisiteService(
            course_repository=repository
        )

        eligibility = service.check_eligibility(
            get_current_student_id(),
            course_id
        )

    return render_template(
        "student/course_details.html",
        course=course,
        terms=terms,
        term_id=term_id,
        prerequisites=prerequisites,
        sections=sections,
        eligibility=eligibility,
        errors=errors,
        is_admin=is_admin
    )