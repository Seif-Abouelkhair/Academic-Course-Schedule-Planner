from flask import Blueprint, render_template, request, flash, redirect, url_for

from ..services.auth_service import AuthService


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    service = AuthService()

    programs = service.user_repository.get_academic_programs()

    form_data = {
        "full_name": "",
        "email": "",
        "student_number": "",
        "program_id": ""
    }

    if request.method == "POST":

        form_data = {
            "full_name": request.form.get("full_name", ""),
            "email": request.form.get("email", ""),
            "student_number": request.form.get("student_number", ""),
            "program_id": request.form.get("program_id", "")
        }

        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        success, messages = service.register_student(
            full_name=form_data["full_name"],
            email=form_data["email"],
            student_number=form_data["student_number"],
            program_id=form_data["program_id"],
            password=password,
            confirm_password=confirm_password
        )

        if success:
            flash(messages[0], "success")
            return redirect(url_for("home.index"))

        for message in messages:
            flash(message, "error")

    return render_template(
        "auth/register.html",
        programs=programs,
        form_data=form_data
    )