from flask import Blueprint, render_template, request, g

from ..repositories.repository_factory import RepositoryFactory
from ..services.course_service import CourseService
from ..utils.auth_decorators import role_required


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