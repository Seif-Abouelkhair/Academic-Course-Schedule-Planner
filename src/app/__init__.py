from flask import Flask
from . import database


def create_app():
    app = Flask(__name__)

    database.init_app(app)

    from .controllers.home_controller import home_bp
    app.register_blueprint(home_bp)

    return app