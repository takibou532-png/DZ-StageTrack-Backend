"""Student permissions for DZ-StageTrack."""

from rest_framework.permissions import BasePermission

from apps.accounts.permissions import IsStudent


class IsStudentProfileOwner(BasePermission):
    """Permission to only allow student to access their own profile."""

    def has_permission(self, request, view):
        return IsStudent().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        return obj.user == request.user


class IsCVItemOwner(BasePermission):
    """Permission to only allow student to access their own CV items."""

    def has_permission(self, request, view):
        return IsStudent().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        return obj.student.user == request.user
