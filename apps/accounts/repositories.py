"""Accounts repositories for DZ-StageTrack.

All ORM queries for accounts app.
"""

from apps.accounts.models import User, UserRole


class UserRepository:
    """Repository for User model operations.

    All database access for accounts goes through this class.
    """

    @staticmethod
    def get_by_id(user_id: str) -> User | None:
        """Get user by UUID.

        Args:
            user_id: UUID string of the user

        Returns:
            User instance or None if not found
        """
        try:
            return User.objects.get(id=user_id)
        except User.DoesNotExist:
            return None

    @staticmethod
    def get_by_email(email: str) -> User | None:
        """Get user by email (case-insensitive).

        Args:
            email: User's email address

        Returns:
            User instance or None if not found
        """
        try:
            return User.objects.get(email__iexact=email.strip().lower())
        except User.DoesNotExist:
            return None

    @staticmethod
    def email_exists(email: str) -> bool:
        """Check if an email already exists (case-insensitive).

        Args:
            email: Email address to check

        Returns:
            True if email exists, False otherwise
        """
        return User.objects.filter(email__iexact=email.strip().lower()).exists()

    @staticmethod
    def create_user(
        email: str, password: str, role: str = UserRole.STUDENT, **extra_fields
    ) -> User:
        """Create a new user.

        Args:
            email: User's email address
            password: User's password (will be hashed)
            role: User's role
            **extra_fields: Additional user fields

        Returns:
            Created User instance
        """
        return User.objects.create_user(
            email=email, password=password, role=role, **extra_fields
        )

    @staticmethod
    def update_last_login(user: User) -> None:
        """Update user's last_login timestamp.

        Args:
            user: User instance to update
        """
        from django.utils import timezone

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
