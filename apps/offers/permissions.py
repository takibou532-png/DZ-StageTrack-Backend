"""Offer permissions for DZ-StageTrack."""

from rest_framework import permissions

from apps.accounts.models import UserRole
from apps.companies.models import CompanyProfile
from apps.offers.services import InternshipOfferService
from apps.students.models import StudentProfile


class IsCompany(permissions.BasePermission):
    """Allow only company users."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.COMPANY
        )


class IsStudent(permissions.BasePermission):
    """Allow only student users."""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == UserRole.STUDENT
        )


class IsCompanyOwner(permissions.BasePermission):
    """Allow only the company that owns the offer."""

    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated or request.user.role != UserRole.COMPANY:
            return False
        try:
            company = CompanyProfile.objects.get(user=request.user)
        except CompanyProfile.DoesNotExist:
            return False
        return obj.company_id == company.id


class IsStudentOrCompanyOwner(permissions.BasePermission):
    """Allow student (for visible offers) or owning company."""

    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False

        if request.user.role == UserRole.COMPANY:
            try:
                company = CompanyProfile.objects.get(user=request.user)
            except CompanyProfile.DoesNotExist:
                return False
            return obj.company_id == company.id

        if request.user.role == UserRole.STUDENT:
            try:
                student_profile = StudentProfile.objects.get(user=request.user)
            except StudentProfile.DoesNotExist:
                return False
            # Check if offer is visible to student
            return (
                InternshipOfferService.get_visible_offer_for_student(
                    str(obj.id), student_profile
                )
                is not None
            )

        return False
