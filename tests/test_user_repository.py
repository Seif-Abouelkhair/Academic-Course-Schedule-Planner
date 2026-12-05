from unittest.mock import Mock, PropertyMock, patch

import pytest
from mysql.connector.errors import IntegrityError

from src.app.repositories.user_repository import UserRepository


def test_create_student_commits_transaction():
    repository = UserRepository()

    db = Mock()
    cursor = db.cursor.return_value
    cursor.lastrowid = 100

    with patch.object(
        UserRepository,
        "db",
        new_callable=PropertyMock,
        return_value=db
    ):
        user_id = repository.create_student(
            full_name="Test Student",
            email="test@zewailcity.edu.eg",
            password_hash="sample_hash",
            student_number="99999999",
            program_id=1
        )

    assert user_id == 100
    assert cursor.execute.call_count == 2

    db.commit.assert_called_once()
    db.rollback.assert_not_called()
    cursor.close.assert_called_once()


def test_create_student_rolls_back_transaction():
    repository = UserRepository()

    db = Mock()
    cursor = db.cursor.return_value
    cursor.lastrowid = 100

    cursor.execute.side_effect = [
        None,
        IntegrityError("Student insertion failed")
    ]

    with patch.object(
        UserRepository,
        "db",
        new_callable=PropertyMock,
        return_value=db
    ):
        with pytest.raises(IntegrityError):
            repository.create_student(
                full_name="Test Student",
                email="test@zewailcity.edu.eg",
                password_hash="sample_hash",
                student_number="99999999",
                program_id=1
            )

    assert cursor.execute.call_count == 2

    db.rollback.assert_called_once()
    db.commit.assert_not_called()
    cursor.close.assert_called_once()