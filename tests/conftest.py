from pathlib import Path

import pytest
from dotenv import dotenv_values

from src.app import create_app


@pytest.fixture
def app(monkeypatch):
    project_root = Path(__file__).resolve().parents[1]
    test_env_path = project_root / ".env.test"

    if not test_env_path.exists():
        raise RuntimeError(".env.test file is missing.")

    test_config = dotenv_values(test_env_path)

    # Prevent tests from using the development database
    if test_config.get("DB_NAME") != "academic_planner_test":
        raise RuntimeError("Tests must use academic_planner_test.")

    if test_config.get("DB_USER") != "planner_test_user":
        raise RuntimeError("Tests must use planner_test_user.")

    required_keys = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD"
    ]

    for key in required_keys:
        if not test_config.get(key):
            raise RuntimeError(f"Missing test configuration: {key}")

    for key, value in test_config.items():
        if value is not None:
            monkeypatch.setenv(key, value)

    monkeypatch.setenv("SECRET_KEY", "testing-secret-key")

    app = create_app()

    app.config.update(
        TESTING=True,
        SECRET_KEY="testing-secret-key"
    )

    return app


@pytest.fixture
def _push_request_context():
    # Disable pytest-flask's persistent request context.
    # Allow each test-client request to manage its own
    # application context and database connection.
    yield


@pytest.fixture
def client(app):
    return app.test_client()