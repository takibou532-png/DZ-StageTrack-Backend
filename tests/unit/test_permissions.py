"""
Unit tests for RoleRequired permissions.

Tests student, company, admin, anonymous, and inactive user permissions.
"""

import pytest
from rest_framework.test import APIRequestFactory

from apps.accounts.models import UserRole
from apps.accounts.permissions import IsAdmin, IsCompany, IsStudent


class MockUser:
    """Mock user for testing without DB."""

    def __init__(self, role, is_active=True, is_authenticated=True):
        self.role = role
        self.is_active = is_active
        self.is_authenticated = is_authenticated


@pytest.fixture
def request_factory():
    """Provide a request factory for testing."""
    return APIRequestFactory()


class TestIsStudentPermission:
    """Tests for IsStudent permission."""

    def test_allows_student(self, request_factory):
        """Test that student user is allowed."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.STUDENT)

        permission = IsStudent()
        assert permission.has_permission(request, None) is True

    def test_denies_company(self, request_factory):
        """Test that company user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.COMPANY)

        permission = IsStudent()
        assert permission.has_permission(request, None) is False

    def test_denies_admin(self, request_factory):
        """Test that admin user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.ADMIN)

        permission = IsStudent()
        assert permission.has_permission(request, None) is False

    def test_denies_anonymous(self, request_factory):
        """Test that anonymous user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.STUDENT, is_authenticated=False)

        permission = IsStudent()
        assert permission.has_permission(request, None) is False

    def test_denies_inactive_student(self, request_factory):
        """Test that inactive student is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.STUDENT, is_active=False)

        permission = IsStudent()
        assert permission.has_permission(request, None) is False


class TestIsCompanyPermission:
    """Tests for IsCompany permission."""

    def test_allows_company(self, request_factory):
        """Test that company user is allowed."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.COMPANY)

        permission = IsCompany()
        assert permission.has_permission(request, None) is True

    def test_denies_student(self, request_factory):
        """Test that student user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.STUDENT)

        permission = IsCompany()
        assert permission.has_permission(request, None) is False

    def test_denies_admin(self, request_factory):
        """Test that admin user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.ADMIN)

        permission = IsCompany()
        assert permission.has_permission(request, None) is False

    def test_denies_anonymous(self, request_factory):
        """Test that anonymous user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.COMPANY, is_authenticated=False)

        permission = IsCompany()
        assert permission.has_permission(request, None) is False

    def test_denies_inactive_company(self, request_factory):
        """Test that inactive company is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.COMPANY, is_active=False)

        permission = IsCompany()
        assert permission.has_permission(request, None) is False


class TestIsAdminPermission:
    """Tests for IsAdmin permission."""

    def test_allows_admin(self, request_factory):
        """Test that admin user is allowed."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.ADMIN)

        permission = IsAdmin()
        assert permission.has_permission(request, None) is True

    def test_denies_student(self, request_factory):
        """Test that student user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.STUDENT)

        permission = IsAdmin()
        assert permission.has_permission(request, None) is False

    def test_denies_company(self, request_factory):
        """Test that company user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.COMPANY)

        permission = IsAdmin()
        assert permission.has_permission(request, None) is False

    def test_denies_anonymous(self, request_factory):
        """Test that anonymous user is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.ADMIN, is_authenticated=False)

        permission = IsAdmin()
        assert permission.has_permission(request, None) is False

    def test_denies_inactive_admin(self, request_factory):
        """Test that inactive admin is denied."""
        request = request_factory.get("/")
        request.user = MockUser(role=UserRole.ADMIN, is_active=False)

        permission = IsAdmin()
        assert permission.has_permission(request, None) is False
