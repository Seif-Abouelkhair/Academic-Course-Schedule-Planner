import os

from flask import Flask
from dotenv import load_dotenv

from . import database

load_dotenv()


def create_app():
    app = Flask(__name__)

    # Authentication and session configuration
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is missing from the .env file.")

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    # Initialize database
    database.init_app(app)

    # Register controllers
    from .controllers.home_controller import home_bp

    app.register_blueprint(home_bp)

    return app