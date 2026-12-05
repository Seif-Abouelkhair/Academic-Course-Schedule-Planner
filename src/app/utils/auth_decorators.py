from functools import wraps

from flask import (
    session,
    flash,
    redirect,
    url_for,
    abort,
    g,
    current_app
)

from ..repositories.repository_factory import RepositoryFactory


VALID_ROLES = ("student", "admin")


def clear_authentication():
    session.clear()

    csrf_field_name = current_app.config.get(
        "WTF_CSRF_FIELD_NAME",
        "csrf_token"
    )

    g.pop(csrf_field_name, None)
    g.pop("current_user", None)
    g.pop("current_student", None)
    g.pop("current_admin", None)


def login_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        user_id = session.get("user_id")

        if user_id is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        repository = RepositoryFactory.create_user_repository()

        user = repository.find_by_id(user_id)

        if user is None or user["role"] not in VALID_ROLES:
            clear_authentication()

            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        # Refresh session information from the database
        session["role"] = user["role"]
        session["full_name"] = user["full_name"]
        session["email"] = user["email"]

        # Store authenticated identity for the current request
        g.current_user = {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"]
        }

        g.current_student = None
        g.current_admin = None

        if user["role"] == "student":

            student = repository.find_student_by_user_id(
                user_id
            )

            if student is None:
                clear_authentication()
                abort(403)

            g.current_student = student

        elif user["role"] == "admin":

            admin = repository.find_admin_by_user_id(
                user_id
            )

            if admin is None:
                clear_authentication()
                abort(403)

            g.current_admin = admin

        return view_function(*args, **kwargs)

    return wrapped_view


def role_required(*allowed_roles):

    if not allowed_roles:
        raise ValueError(
            "At least one allowed role must be specified."
        )

    if any(role not in VALID_ROLES for role in allowed_roles):
        raise ValueError("Invalid authorization role.")

    def decorator(view_function):

        @wraps(view_function)
        @login_required
        def wrapped_view(*args, **kwargs):

            if g.current_user["role"] not in allowed_roles:
                abort(403)

            return view_function(*args, **kwargs)

        return wrapped_view

    return decorator


def get_current_student_id():

    student = getattr(g, "current_student", None)

    if student is None:
        abort(403)

    return student["student_id"]


def require_student_ownership(student_id):

    current_student_id = get_current_student_id()

    if current_student_id != student_id:
        abort(403)