from flask import (
    Blueprint,
    render_template,
    request,
    flash,
    redirect,
    url_for,
    session,
    g,
    current_app
)

from flask_wtf.csrf import generate_csrf

from ..services.auth_service import AuthService


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


# FR-01: Student Registration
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


# FR-02: Login
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    service = AuthService()

    form_data = {
        "email": ""
    }

    if request.method == "POST":

        form_data["email"] = request.form.get("email", "")
        password = request.form.get("password", "")

        success, result = service.authenticate_user(
            email=form_data["email"],
            password=password
        )

        if success:

            # Clear previous session information
            session.clear()

            # Remove any cached CSRF token
            csrf_field_name = current_app.config.get(
                "WTF_CSRF_FIELD_NAME",
                "csrf_token"
            )

            g.pop(csrf_field_name, None)

            # Generate a fresh CSRF token
            generate_csrf()

            # Store authenticated user information
            session["user_id"] = result["user_id"]
            session["full_name"] = result["full_name"]
            session["email"] = result["email"]
            session["role"] = result["role"]

            flash("Login successful.", "success")

            # Redirect according to account role
            if result["role"] == "admin":
                return redirect(
                    url_for("home.admin_dashboard")
                )

            return redirect(
                url_for("home.student_dashboard")
            )

        flash(result, "error")

    return render_template(
        "auth/login.html",
        form_data=form_data
    )


# FR-02: Logout
@auth_bp.route("/logout", methods=["POST"])
def logout():

    session.clear()

    # Remove any cached CSRF token
    csrf_field_name = current_app.config.get(
        "WTF_CSRF_FIELD_NAME",
        "csrf_token"
    )

    g.pop(csrf_field_name, None)

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("home.index"))