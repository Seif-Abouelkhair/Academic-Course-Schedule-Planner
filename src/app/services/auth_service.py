import re

from flask import current_app
from ..patterns.password_adapter import WerkzeugPasswordAdapter
from mysql.connector.errors import IntegrityError

from ..repositories.repository_factory import RepositoryFactory


DUMMY_PASSWORD_HASH = WerkzeugPasswordAdapter().hash_password(
    "dummy-password-for-invalid-login"
)


class AuthService:

    def __init__(self, password_hasher=None):
        self.password_hasher = (WerkzeugPasswordAdapter() if password_hasher is None
                                else password_hasher)
        self.dummy_password_hash = (DUMMY_PASSWORD_HASH if password_hasher is None
                                    else self.password_hasher.hash_password(
                                        "dummy-password-for-invalid-login"))
        self.user_repository = (
            RepositoryFactory.create_user_repository()
        )

    def validate_registration(
        self,
        full_name,
        email,
        student_number,
        program_id,
        password,
        confirm_password
    ):
        errors = []

        full_name = full_name.strip()
        email = email.strip().lower()
        student_number = student_number.strip()

        university_domain = current_app.config[
            "UNIVERSITY_EMAIL_DOMAIN"
        ].lower()

        min_length = current_app.config[
            "PASSWORD_MIN_LENGTH"
        ]

        # Full name validation
        if not full_name:
            errors.append("Full name is required.")
        elif len(full_name) > 100:
            errors.append("Full name is too long.")

        # University email validation
        email_pattern = (
            r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
            + re.escape(university_domain)
        )

        if not email:
            errors.append("Email is required.")
        elif len(email) > 150:
            errors.append("Email is too long.")
        elif not re.fullmatch(email_pattern, email):
            errors.append(
                f"Use a university email ending with "
                f"@{university_domain}."
            )
        elif self.user_repository.email_exists(email):
            errors.append("Email is already registered.")

        # Student number validation
        if not student_number:
            errors.append("Student number is required.")
        elif len(student_number) > 30:
            errors.append("Student number is too long.")
        elif self.user_repository.student_number_exists(
            student_number
        ):
            errors.append(
                "Student number is already registered."
            )

        # Academic program validation
        try:
            program_id = int(program_id)

            if not self.user_repository.program_exists(
                program_id
            ):
                errors.append("Invalid academic program.")

        except (ValueError, TypeError):
            errors.append("Select an academic program.")

        # Password validation
        if len(password) < min_length:
            errors.append(
                f"Password must contain at least "
                f"{min_length} characters."
            )

        if len(password) > 128:
            errors.append("Password is too long.")

        if not re.search(r"[A-Z]", password):
            errors.append(
                "Password must contain an uppercase letter."
            )

        if not re.search(r"[a-z]", password):
            errors.append(
                "Password must contain a lowercase letter."
            )

        if not re.search(r"[0-9]", password):
            errors.append(
                "Password must contain a number."
            )

        if not re.search(r"[^A-Za-z0-9\s]", password):
            errors.append(
                "Password must contain a special character."
            )

        if password != confirm_password:
            errors.append("Passwords do not match.")

        return errors

    def register_student(
        self,
        full_name,
        email,
        student_number,
        program_id,
        password,
        confirm_password
    ):
        errors = self.validate_registration(
            full_name,
            email,
            student_number,
            program_id,
            password,
            confirm_password
        )

        if errors:
            return False, errors

        password_hash = self.password_hasher.hash_password(password)

        try:
            self.user_repository.create_student(
                full_name=full_name.strip(),
                email=email.strip().lower(),
                password_hash=password_hash,
                student_number=student_number.strip(),
                program_id=int(program_id)
            )

        except IntegrityError:
            return False, [
                "Registration failed because account "
                "information is duplicated or invalid."
            ]

        return True, ["Account created successfully."]

    def authenticate_user(self, email, password):
        email = email.strip().lower()

        error_message = "Invalid email or password."

        # Validate submitted credentials
        if not email or not password:
            return False, error_message

        if len(email) > 150 or len(password) > 128:
            return False, error_message

        # Retrieve the registered account
        user = self.user_repository.find_by_email(email)

        # Perform password verification even if the account
        # does not exist to reduce timing differences
        password_hash = (
            user["password_hash"]
            if user is not None
            else self.dummy_password_hash
        )

        password_valid = self.password_hasher.verify_password(
            password_hash,
            password
        )

        if user is None or not password_valid:
            return False, error_message

        # Reject unsupported account roles
        if user["role"] not in ("student", "admin"):
            return False, error_message

        # Return authenticated user information
        # without exposing the password hash
        authenticated_user = {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "role": user["role"]
        }

        return True, authenticated_user
