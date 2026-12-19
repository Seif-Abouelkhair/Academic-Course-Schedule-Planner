"""Architecture verification for bonus 1A–1D."""
import ast
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.app import create_app
from src.app import config
from src.app.database import get_db
from src.app.patterns.gpa_strategy import (
    AllAttemptsStrategy, BestAttemptStrategy, LatestAttemptStrategy, strategy_for,
)
from src.app.patterns.password_adapter import PasswordHasher, WerkzeugPasswordAdapter
from src.app.services.auth_service import AuthService


def test_registered_domain_blueprints(app):
    assert {"home", "auth", "course", "semester_plans", "academic_progress", "admin"} <= set(app.blueprints)


def test_factory_per_app_configuration_and_connection_isolation(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("SECRET_KEY", "dev-only-secret")
    monkeypatch.setenv("DB_NAME", "academic_planner")
    monkeypatch.setenv("DB_USER", "planner_user")
    monkeypatch.setenv("DB_HOST", "old-host")
    dev = create_app("development", {"DB_PASSWORD": "dev-password"})
    (tmp_path / ".env.test").write_text(
        "SECRET_KEY=test-only-secret\nDB_HOST=test-host\nDB_PORT=3307\n"
        "DB_NAME=academic_planner_test\nDB_USER=planner_test_user\nDB_PASSWORD=test-password\n"
    )
    testing = create_app("testing")
    monkeypatch.setenv("DB_HOST", "changed-host")

    assert dev.config["SECRET_KEY"] == "dev-only-secret"
    assert testing.config["SECRET_KEY"] == "test-only-secret"
    assert not dev.testing
    assert testing.testing
    assert dev.config["DB_NAME"] == "academic_planner"
    assert testing.config["DB_NAME"] == "academic_planner_test"

    connections = [Mock(), Mock()]
    connect = Mock(side_effect=connections)
    monkeypatch.setattr("src.app.database.mysql.connector.connect", connect)
    with dev.app_context():
        assert get_db() is connections[0]
        assert get_db() is connections[0]
    with testing.app_context():
        assert get_db() is connections[1]
    assert connect.call_args_list[0].kwargs["host"] == "old-host"
    assert connect.call_args_list[1].kwargs["host"] == "test-host"
    assert connect.call_args_list[1].kwargs["database"] == "academic_planner_test"
    assert connect.call_args_list[1].kwargs["port"] == 3307
    for connection in connections:
        connection.close.assert_called_once()


def test_factory_refuses_non_test_database(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    with pytest.raises(RuntimeError, match="isolated"):
        create_app("testing", {
            "SECRET_KEY": "test-only-secret", "DB_HOST": "localhost",
            "DB_NAME": "academic_planner", "DB_USER": "planner_user",
            "DB_PASSWORD": "test-password",
        })


def test_factory_production_cookie_and_configuration(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    settings = {
        "SECRET_KEY": "production-private-test-placeholder",
        "DB_HOST": "example.invalid", "DB_NAME": "academic_planner",
        "DB_USER": "planner_user", "DB_PASSWORD": "private-test-placeholder",
    }
    production = create_app("production", settings)
    assert production.config["SESSION_COOKIE_SECURE"] is True
    assert production.config["SESSION_COOKIE_HTTPONLY"] is True
    assert not production.testing
    assert not production.debug
    with pytest.raises(RuntimeError, match="private secret"):
        create_app("production", {**settings, "SECRET_KEY": "testing-secret-key"})
    with pytest.raises(ValueError, match="Unknown"):
        create_app("typo", settings)


def test_repository_boundary_has_no_storage_calls_in_controllers_or_services():
    source = Path(__file__).resolve().parents[1] / "src" / "app"
    for folder in ("controllers", "services"):
        for path in (source / folder).glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                    assert name not in {"get_db", "cursor", "execute", "executemany", "commit", "rollback"}, path
                if isinstance(node, ast.ImportFrom):
                    assert not (node.module or "").endswith(".database"), path


def test_werkzeug_adapter_preserves_existing_hashes():
    from werkzeug.security import generate_password_hash, check_password_hash
    adapter = WerkzeugPasswordAdapter()
    assert isinstance(adapter, PasswordHasher)
    legacy_hash = generate_password_hash("ExistingPassword!")
    assert adapter.verify_password(legacy_hash, "ExistingPassword!")
    assert not adapter.verify_password(legacy_hash, "incorrect")
    new_hash = adapter.hash_password("NewPassword!")
    assert new_hash != "NewPassword!"
    assert check_password_hash(new_hash, "NewPassword!")


def test_auth_service_uses_adapter_for_missing_and_existing_user():
    adapter = Mock(spec=PasswordHasher)
    adapter.hash_password.return_value = "dummy-hash"
    adapter.verify_password.return_value = False
    service = AuthService(password_hasher=adapter)
    service.user_repository = Mock()
    service.user_repository.find_by_email.return_value = None
    assert service.authenticate_user("missing@example.com", "x")[0] is False
    adapter.verify_password.assert_called_once_with("dummy-hash", "x")
    adapter.verify_password.reset_mock()
    adapter.verify_password.return_value = True
    service.user_repository.find_by_email.return_value = {
        "user_id": 7, "full_name": "Student", "email": "student@example.com",
        "password_hash": "stored-hash", "role": "student",
    }
    success, account = service.authenticate_user("student@example.com", "secret")
    assert success
    assert "password_hash" not in account
    adapter.verify_password.assert_called_once_with("stored-hash", "secret")


@pytest.mark.parametrize("policy,strategy_type,expected", [
    ("all_attempts", AllAttemptsStrategy, [1, 2, 3]),
    ("latest_attempt", LatestAttemptStrategy, [2, 3]),
    ("best_attempt", BestAttemptStrategy, [1, 3]),
])
def test_interchangeable_repeat_strategies(policy, strategy_type, expected):
    records = [
        {"course_id": 1, "completed_course_id": 1, "start_date": "2025-09-01", "grade": "A"},
        {"course_id": 1, "completed_course_id": 2, "start_date": "2026-02-01", "grade": "B"},
        {"course_id": 2, "completed_course_id": 3, "start_date": "2026-02-01", "grade": "A"},
    ]
    strategy = strategy_for(policy)
    assert isinstance(strategy, strategy_type)
    assert [r["completed_course_id"] for r in strategy.select(records, {"A": 4, "B": 3})] == expected
    assert len(records) == 3
