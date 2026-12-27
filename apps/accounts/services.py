"""Accounts services for DZ-StageTrack.

Business logic for accounts app.
"""

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole
from apps.accounts.repositories import UserRepository
from apps.core.exceptions import (
    AccountDisabled,
    EmailAlreadyUsed,
    InvalidCredentials,
)


class AuthService:
    """Authentication service containing business logic for user auth.

    No ORM queries here - all database access goes through UserRepository.
    """

    @staticmethod
    @transaction.atomic
    def register(email: str, password: str, role: str = UserRole.STUDENT) -> User:
        """Register a new user.

        Args:
            email: User's email address
            password: User's password
            role: User's role (STUDENT or COMPANY only)

        Returns:
            Created User instance

        Raises:
            EmailAlreadyUsed: If email is already registered
            DjangoValidationError: If password doesn't meet requirements
            ValueError: If role is not STUDENT or COMPANY
        """
        # Only STUDENT and COMPANY can self-register
        if role not in (UserRole.STUDENT, UserRole.COMPANY):
            raise ValueError("Only STUDENT and COMPANY roles can be registered.")

        # Check email uniqueness (case-insensitive)
        if UserRepository.email_exists(email):
            raise EmailAlreadyUsed(details={"email": email})

        # Validate password strength
        validate_password(password)

        # Create user (UserManager handles email normalization and password hashing)
        user = UserRepository.create_user(email=email, password=password, role=role)
        return user

    @staticmethod
    def authenticate(email: str, password: str) -> User:
        """Authenticate a user with email and password.

        Uses generic error message to prevent user enumeration.

        Args:
            email: User's email address
            password: User's password

        Returns:
            Authenticated User instance

        Raises:
            InvalidCredentials: If email not found or password incorrect
            AccountDisabled: If user account is inactive
        """
        user = UserRepository.get_by_email(email)

        if user is None or not user.check_password(password):
            # Generic error to prevent user enumeration
            raise InvalidCredentials()

        if not user.is_active:
            raise AccountDisabled()

        return user

    @staticmethod
    def issue_tokens(user: User) -> dict[str, str]:
        """Issue JWT access and refresh tokens for a user.

        Adds custom claims (role, email) to the access token.

        Args:
            user: User instance to issue tokens for

        Returns:
            Dictionary with 'access' and 'refresh' token strings
        """
        refresh = RefreshToken.for_user(user)
        # Add custom claims to access token
        refresh.access_token["role"] = user.role
        refresh.access_token["email"] = user.email

        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }

    @staticmethod
    def logout(refresh_token: str) -> None:
        """Blacklist a refresh token.

        Args:
            refresh_token: Refresh token string to blacklist

        Raises:
            InvalidCredentials: If token is invalid or already blacklisted
        """
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
        except Exception as e:
            # Invalid token, already blacklisted, or malformed
            raise InvalidCredentials(detail="Invalid or expired refresh token.") from e
