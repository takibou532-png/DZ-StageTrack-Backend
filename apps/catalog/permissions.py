"""Catalog permissions for DZ-StageTrack.

Permission classes for catalog app.
"""

from rest_framework import permissions


class IsAdminOrReadOnly(permissions.BasePermission):
    """
    Allow read access to any authenticated user.
    Write access only to admin users.
    """

    def has_permission(self, request, view) -> bool:
        """Check permission based on method and user role."""
        # Require authentication for all endpoints
        if not request.user or not request.user.is_authenticated:
            return False

        if not request.user.is_active:
            return False

        # Read methods allowed for any authenticated user
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write methods only for admins
        return request.user.role == "admin"
