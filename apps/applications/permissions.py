"""Applications permissions for DZ-StageTrack."""

from rest_framework import permissions

from apps.accounts.models import UserRole


class IsStudent(permissions.BasePermission):
    """Allow only student users."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.STUDENT
        )


class IsCompany(permissions.BasePermission):
    """Allow only company users."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.COMPANY
        )
