"""
Core permissions for DZ-StageTrack.

Base permission classes. Role-based permissions will be added in step 2.
"""

from rest_framework.permissions import BasePermission


class BasePermissionClass(BasePermission):
    """Base permission class for the project.

    Extend this class for custom permissions.
    """

    pass
