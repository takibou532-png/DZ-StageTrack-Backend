"""
Unit tests for UserManager.

Tests email normalization, empty email/password rejection, superuser creation.
"""

import pytest
from django.contrib.auth.hashers import check_password

from apps.accounts.models import User, UserRole


@pytest.mark.django_db
class TestUserManager:
    """Tests for UserManager."""

    def test_create_user_normalizes_email(self):
        """Test that email is normalized to lowercase."""
        user = User.objects.create_user(
            email="TEST@EXAMPLE.COM", password="securepass123", role=UserRole.STUDENT
        )
        assert user.email == "test@example.com"

    def test_create_user_strips_email_whitespace(self):
        """Test that email whitespace is stripped."""
        user = User.objects.create_user(
            email="  test@example.com  ",
            password="securepass123",
            role=UserRole.STUDENT,
        )
        assert user.email == "test@example.com"

    def test_create_user_rejects_empty_email(self):
        """Test that empty email raises ValueError."""
        with pytest.raises(ValueError, match="email must be set"):
            User.objects.create_user(email="", password="securepass123")

    def test_create_user_rejects_empty_password(self):
        """Test that empty password raises ValueError."""
        with pytest.raises(ValueError, match="password must be set"):
            User.objects.create_user(email="test@example.com", password="")

    def test_create_user_hashes_password_with_argon2(self):
        """Test that password is hashed with Argon2."""
        user = User.objects.create_user(
            email="test@example.com", password="securepass123", role=UserRole.STUDENT
        )
        # Argon2 hashes start with $argon2
        assert user.password.startswith("argon2$")
        # Password should not be stored in plain text
        assert user.password != "securepass123"
        # But check_password should work
        assert check_password("securepass123", user.password)

    def test_create_superuser_has_admin_role(self):
        """Test that create_superuser sets role to ADMIN."""
        user = User.objects.create_superuser(
            email="admin@example.com", password="securepass123"
        )
        assert user.role == UserRole.ADMIN
        assert user.is_staff is True
        assert user.is_superuser is True

    def test_create_superuser_rejects_non_admin_role(self):
        """Test that create_superuser rejects non-ADMIN role."""
        with pytest.raises(ValueError, match="Superuser must have role=ADMIN"):
            User.objects.create_superuser(
                email="admin@example.com",
                password="securepass123",
                role=UserRole.STUDENT,
            )

    def test_create_user_defaults(self):
        """Test default values for new user."""
        user = User.objects.create_user(
            email="test@example.com", password="securepass123"
        )
        assert user.role == UserRole.STUDENT
        assert user.is_active is True
        assert user.is_staff is False
        assert user.is_superuser is False


@pytest.mark.django_db
class TestUserModel:
    """Tests for User model behavior."""

    def test_email_uniqueness_case_insensitive(self):
        """Test that email uniqueness is case-insensitive."""
        User.objects.create_user(
            email="test@example.com", password="securepass123", role=UserRole.STUDENT
        )
        # Trying to create with different case should fail
        from django.db import IntegrityError

        with pytest.raises(IntegrityError):
            User.objects.create_user(
                email="TEST@EXAMPLE.COM",
                password="securepass123",
                role=UserRole.COMPANY,
            )

    def test_save_normalizes_email(self):
        """Test that save() normalizes email."""
        user = User.objects.create_user(
            email="test@example.com", password="securepass123", role=UserRole.STUDENT
        )
        user.email = "NEW@EXAMPLE.COM"
        user.save()
        assert user.email == "new@example.com"
