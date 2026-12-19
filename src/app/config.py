"""Per-application configuration profiles (no mutation of process environment)."""

import os
from pathlib import Path

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_KEYS = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD")
CONFIGURATION_KEYS = (*DATABASE_KEYS, "SECRET_KEY", "UNIVERSITY_EMAIL_DOMAIN",
                      "PASSWORD_MIN_LENGTH", "CALENDAR_TIMEZONE")


def load_configuration(config_name=None, overrides=None):
    """Resolve a new app's settings once; testing never reads development DB settings."""
    name = config_name if config_name is not None else os.environ.get("APP_CONFIG", "development")
    if name not in {"development", "testing", "production"}:
        raise ValueError("Unknown application configuration profile.")

    settings = {
        "DB_PORT": "3306",
        "UNIVERSITY_EMAIL_DOMAIN": "zewailcity.edu.eg",
        "PASSWORD_MIN_LENGTH": "8",
        "CALENDAR_TIMEZONE": "Africa/Cairo",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": name == "production",
        "TESTING": name == "testing",
        "DEBUG": False,
        "CONFIG_NAME": name,
    }

    path = PROJECT_ROOT / (".env.test" if name == "testing" else ".env")
    file_values = dotenv_values(path)
    settings.update({key: file_values[key] for key in CONFIGURATION_KEYS
                     if file_values.get(key) is not None})

    # Production/development permit environment-based deployment configuration.
    # Testing deliberately does not fall back to ambient development variables.
    if name != "testing":
        settings.update({key: os.environ[key] for key in CONFIGURATION_KEYS if key in os.environ})

    settings.update(overrides or {})
    settings["DB_PORT"] = int(settings["DB_PORT"])
    settings["PASSWORD_MIN_LENGTH"] = int(settings["PASSWORD_MIN_LENGTH"])

    if not settings.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY is missing from the application configuration.")

    if name == "testing":
        if settings.get("DB_NAME") != "academic_planner_test" or settings.get("DB_USER") != "planner_test_user":
            raise RuntimeError("Testing must use the isolated academic_planner_test database and planner_test_user.")
    if name in {"testing", "production"}:
        if any(not settings.get(key) for key in DATABASE_KEYS):
            raise RuntimeError("Database configuration is incomplete.")
    if name == "production" and settings["SECRET_KEY"] in {"testing-secret-key", "your_secret_key"}:
        raise RuntimeError("Production requires a private secret key.")

    return settings
