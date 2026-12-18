from flask import Blueprint, g, render_template, session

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


# FR-03: Read-only personal profile; identity always comes from authentication.
@home_bp.route("/student/profile")
@role_required("student")
def student_profile():
    return render_template(
        "student/profile.html",
        profile={
            "full_name": g.current_user["full_name"],
            "email": g.current_user["email"],
            "student_number": g.current_student["student_number"],
            "program_name": g.current_student["program_name"]
        }
    )


@home_bp.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    return render_template(
        "admin/dashboard.html",
        full_name=session["full_name"]
    )