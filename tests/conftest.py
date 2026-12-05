import pytest

from src.app import create_app


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "testing-secret-key")

    app = create_app()

    app.config.update(
        TESTING=True,
        SECRET_KEY="testing-secret-key"
    )

    return app


@pytest.fixture
def client(app):
    return app.test_client()