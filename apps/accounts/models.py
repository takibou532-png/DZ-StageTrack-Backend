"""Accounts models for DZ-StageTrack.

Custom User model with email-based authentication and roles.
"""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import BaseModel


class UserRole(models.TextChoices):
    """User roles in the system."""

    STUDENT = "student", _("Student")
    COMPANY = "company", _("Company")
    ADMIN = "admin", _("Admin")


class UserManager(BaseUserManager):
    """Custom manager for User model.

    Handles user creation with email normalization and validation.
    """

    def create_user(
        self, email: str, password: str, role: str = UserRole.STUDENT, **extra_fields
    ) -> "User":
        """Create and return a regular user with the given email and password.

        Args:
            email: User's email address (will be normalized to lowercase)
            password: User's password (will be hashed)
            role: User's role (STUDENT, COMPANY, or ADMIN)
            **extra_fields: Additional fields for the user

        Returns:
            Created User instance

        Raises:
            ValueError: If email or password is empty
        """
        if not email:
            raise ValueError(_("The email must be set"))
        if not password:
            raise ValueError(_("The password must be set"))

        email = self.normalize_email(email).strip().lower()
        user = self.model(email=email, role=role, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra_fields) -> "User":
        """Create and return a superuser with ADMIN role.

        Args:
            email: Admin's email address
            password: Admin's password
            **extra_fields: Additional fields

        Returns:
            Created superuser User instance
        """
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", UserRole.ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))
        if extra_fields.get("role") != UserRole.ADMIN:
            raise ValueError(_("Superuser must have role=ADMIN."))

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Custom User model for DZ-StageTrack.

    Uses email as the unique identifier (USERNAME_FIELD) instead of username.
    No first_name/last_name - those belong to profiles created in step 4.
    """

    email = models.EmailField(
        _("email address"),
        unique=True,
        db_index=True,
        help_text=_("Unique email address for the user."),
    )
    role = models.CharField(
        _("role"),
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
        db_index=True,
        help_text=_("User role: student, company, or admin."),
    )
    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts."
        ),
    )
    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into this admin site."),
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["role"]

    objects = UserManager()

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.email

    def save(self, *args, **kwargs):
        """Normalize email to lowercase before saving."""
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def get_full_name(self) -> str:
        """Return the email as the full name (no first/last name in this model)."""
        return self.email

    def get_short_name(self) -> str:
        """Return the email as the short name."""
        return self.email
