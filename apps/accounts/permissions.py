"""Accounts permissions for DZ-StageTrack.

Permission classes for accounts app.
"""

from rest_framework import permissions


class RoleRequired(permissions.BasePermission):
    """Base permission class that checks for a specific role.

    Requires an authenticated and active user with the matching role.
    Object-level ownership permissions will be added with the
    profiles/offers/applications steps.
    """

    required_role: str = None
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        """Check if user has the required role.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user is authenticated, active, and has required role
        """
        if not request.user or not request.user.is_authenticated:
            return False

        if not request.user.is_active:
            return False

        if self.required_role is None:
            return True

        return request.user.role == self.required_role


class IsStudent(RoleRequired):
    """Permission that allows only STUDENT role users."""

    required_role = "student"
    message = "Only students can access this resource."


class IsCompany(RoleRequired):
    """Permission that allows only COMPANY role users."""

    required_role = "company"
    message = "Only companies can access this resource."


class IsAdmin(RoleRequired):
    """Permission that allows only ADMIN role users."""

    required_role = "admin"
    message = "Only admins can access this resource."
