"""Company permissions for DZ-StageTrack."""

from rest_framework.permissions import BasePermission

from apps.accounts.permissions import IsCompany


class IsCompanyProfileOwner(BasePermission):
    """Permission to only allow company to access their own profile."""

    def has_permission(self, request, view):
        return IsCompany().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        return obj.user == request.user
