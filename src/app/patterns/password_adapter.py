"""Adapt Werkzeug's hashing API to the application's password interface."""

from abc import ABC, abstractmethod

from werkzeug.security import check_password_hash, generate_password_hash


class PasswordHasher(ABC):
    @abstractmethod
    def hash_password(self, password):
        """Return an encoded password hash."""

    @abstractmethod
    def verify_password(self, encoded_hash, password):
        """Verify a submitted password against an encoded hash."""


class WerkzeugPasswordAdapter(PasswordHasher):
    def hash_password(self, password):
        return generate_password_hash(password)

    def verify_password(self, encoded_hash, password):
        return check_password_hash(encoded_hash, password)
