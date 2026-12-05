from functools import wraps

from flask import (
    session,
    flash,
    redirect,
    url_for,
    abort
)

from ..repositories.repository_factory import RepositoryFactory


def login_required(view_function):

    @wraps(view_function)
    def wrapped_view(*args, **kwargs):

        user_id = session.get("user_id")

        if user_id is None:
            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        repository = RepositoryFactory.create_user_repository()
        user = repository.find_by_id(user_id)

        if user is None or user["role"] not in ("student", "admin"):
            session.clear()

            flash("Please log in to continue.", "error")
            return redirect(url_for("auth.login"))

        session["role"] = user["role"]
        session["full_name"] = user["full_name"]
        session["email"] = user["email"]

        return view_function(*args, **kwargs)

    return wrapped_view


def role_required(*allowed_roles):

    def decorator(view_function):

        @wraps(view_function)
        @login_required
        def wrapped_view(*args, **kwargs):

            if session.get("role") not in allowed_roles:
                abort(403)

            return view_function(*args, **kwargs)

        return wrapped_view

    return decorator