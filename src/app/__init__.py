import os

from flask import Flask
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

from . import database

load_dotenv()

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)

    # Authentication and session configuration
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing from the .env file.")

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Registration configuration
    app.config["UNIVERSITY_EMAIL_DOMAIN"] = os.getenv(
        "UNIVERSITY_EMAIL_DOMAIN", "zewailcity.edu.eg"
    )

    app.config["PASSWORD_MIN_LENGTH"] = int(
        os.getenv("PASSWORD_MIN_LENGTH", "8")
    )

    # Initialize security protection
    csrf.init_app(app)

    # Initialize database
    database.init_app(app)

    # Register controllers
    from .controllers.home_controller import home_bp
    from .controllers.auth_controller import auth_bp

    app.register_blueprint(home_bp)
    app.register_blueprint(auth_bp)

    return app