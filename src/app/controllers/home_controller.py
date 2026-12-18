from flask import Blueprint, render_template, session

from ..services.dashboard_service import DashboardService

from ..utils.auth_decorators import (
    role_required,
    get_current_student_id
)


home_bp = Blueprint("home", __name__)


@home_bp.route("/")
def index():
    return render_template("index.html")


# FR-21: Visual academic dashboard
@home_bp.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    return render_template(
        "student/dashboard.html",
        full_name=session["full_name"],
        dashboard=DashboardService().get_dashboard(
            get_current_student_id()
        )
    )


@home_bp.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    return render_template(
        "admin/dashboard.html",
        full_name=session["full_name"]
    )