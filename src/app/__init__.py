import os

from flask import Flask, render_template, request
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect
from mysql.connector import Error as MySQLError, errorcode

from . import database

load_dotenv()

csrf = CSRFProtect()

# NFR-08: Only connection/availability failures receive the retry response.
DATABASE_UNAVAILABLE_CODES = frozenset({
    errorcode.CR_CONNECTION_ERROR,
    errorcode.CR_CONN_HOST_ERROR,
    errorcode.CR_UNKNOWN_HOST,
    errorcode.CR_SERVER_GONE_ERROR,
    errorcode.CR_SERVER_LOST,
    errorcode.CR_SERVER_LOST_EXTENDED,
    errorcode.ER_CON_COUNT_ERROR,
    errorcode.ER_BAD_HOST_ERROR,
    errorcode.ER_SERVER_SHUTDOWN,
})


def create_app():

    app = Flask(__name__)

    # Authentication and session configuration
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError(
            "SECRET_KEY is missing from the .env file."
        )

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Registration configuration
    app.config["UNIVERSITY_EMAIL_DOMAIN"] = os.getenv(
        "UNIVERSITY_EMAIL_DOMAIN",
        "zewailcity.edu.eg"
    )

    app.config["PASSWORD_MIN_LENGTH"] = int(
        os.getenv("PASSWORD_MIN_LENGTH", "8")
    )

    # FR-24: IANA time zone used for exported calendar events
    app.config["CALENDAR_TIMEZONE"] = os.getenv(
        "CALENDAR_TIMEZONE",
        "Africa/Cairo"
    )

    # Initialize security protection
    csrf.init_app(app)

    # Initialize database
    database.init_app(app)

    # Register controllers
    from .controllers.home_controller import home_bp
    from .controllers.auth_controller import auth_bp

    from .controllers.academic_progress_controller import (
        academic_progress_bp
    )

    from .controllers.course_controller import course_bp

    app.register_blueprint(home_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(academic_progress_bp)
    app.register_blueprint(course_bp)

    from .controllers.semester_plan_controller import semester_plan_bp
    app.register_blueprint(semester_plan_bp)

    from .controllers.admin_controller import admin_bp
    app.register_blueprint(admin_bp)

    # Bonus Part 2 (FR-23 to FR-27): requirements evolution
    from .controllers.export_controller import export_bp
    from .controllers.gpa_calculator_controller import gpa_calculator_bp

    app.register_blueprint(export_bp)
    app.register_blueprint(gpa_calculator_bp)

    # FR-03: Access Denied error handler
    @app.errorhandler(403)
    def forbidden(error):

        return render_template("errors/403.html"), 403

    # NFR-08: Provide understandable feedback without exposing database details.
    @app.errorhandler(MySQLError)
    def database_unavailable(error):

        if error.errno not in DATABASE_UNAVAILABLE_CODES:
            # Do not misclassify constraint violations or programming errors.
            raise error

        app.logger.warning("Database temporarily unavailable (code %s).", error.errno)
        return render_template("errors/503.html"), 503, {"Retry-After": "30"}

    # FR-03: Prevent caching of dynamic responses
    @app.after_request
    def prevent_sensitive_page_caching(response):

        if request.endpoint != "static":

            response.headers["Cache-Control"] = (
                "no-store, no-cache, must-revalidate, "
                "private, max-age=0"
            )

            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"

        return response

    return app
